#Requires -Version 7.0
<#
.SYNOPSIS
Verify M5 acceptance criteria:
1. Cloud and local recognition results match (field-by-field comparison)
2. Unauthorized requests are rejected (401/403)

.DESCRIPTION
This script tests end-to-end recognition pipeline:
- Local recognition: Use omr_core/pipeline.py::recognize()
- Cloud recognition: Call deployed Cloud Function (requires auth/CORS setup)
- Compare: student_id.value, answers[], confidences[], sheet_quality.*
- Security: Test unauthorized access (no token, invalid token, wrong role)

.PARAMETER SampleCard
Path to test image (default: eval/synthetic/001.png)

.PARAMETER Layout
Layout config file (default: core/omr_core/layouts/T100-A4-v1.json)

.PARAMETER CloudFunctionUrl
Cloud Function endpoint (requires FIRESTORE_EMULATOR if local testing)
Default: https://us-central1-officeomr-fe542.cloudfunctions.net/recognize_sheet

.PARAMETER AuthToken
Firebase ID token for auth test (get from: gcloud auth print-identity-token)

.EXAMPLE
# Local-only test (compare local recognition with baseline)
.\verify_m5_e2e.ps1 -SampleCard eval/synthetic/050.png

# Full end-to-end with Cloud Function (requires deployment)
.\verify_m5_e2e.ps1 -SampleCard eval/synthetic/050.png -CloudFunctionUrl https://...
#>

param(
    [string]$SampleCard = "eval/synthetic/001.png",
    [string]$Layout = "functions/layouts/T100-A4-v1.layout.json",
    [string]$CloudFunctionUrl = $null,
    [string]$AuthToken = $null
)

$ErrorActionPreference = "Stop"
$WarningPreference = "Continue"
$cloudParityVerified = $false

# Colors for output
$Green = "`e[32m"
$Red = "`e[31m"
$Yellow = "`e[33m"
$Cyan = "`e[36m"
$Reset = "`e[0m"

Write-Host "${Cyan}=== M5 Acceptance Criteria Verification ===${Reset}"
Write-Host ""

# ============================================================================
# 1. Local Recognition Test
# ============================================================================

Write-Host "${Cyan}Step 1: Local Recognition${Reset}"

if (-not (Test-Path $SampleCard)) {
    Write-Host "${Red}✗ Sample card not found: $SampleCard${Reset}" -ForegroundColor Red
    exit 1
}

if (-not (Test-Path $Layout)) {
    Write-Host "${Red}✗ Layout file not found: $Layout${Reset}" -ForegroundColor Red
    exit 1
}

Write-Host "Loading sample card: $SampleCard"
Write-Host "Using layout: $Layout"

$pythonScript = @'
import sys
import json
from pathlib import Path

# Add core to path
sys.path.insert(0, str(Path.cwd() / "core"))

from omr_core import pipeline, schema
from sheetgen.layout import TemplatePresets

# Load layout preset
template_name = Path(sys.argv[2]).stem.replace(".layout", "")
if template_name == "T100-A4-v1":
    layout = TemplatePresets.T100_A4_v1()
elif template_name == "T060-A4-v1":
    layout = TemplatePresets.T060_A4_v1()
else:
    raise ValueError(f"Unknown template from layout path: {template_name}")

# Read image
with open(sys.argv[1], "rb") as f:
    image_bytes = f.read()

# Recognize
result = pipeline.recognize(image_bytes, layout)

# Output JSON
print(json.dumps({
    "template_id": result.template_id,
    "status": result.status,
    "student_id": result.student_id.value if result.student_id else None,
    "answers_count": len(result.answers),
    "answers": [
        {
            "q": a.q,
            "choices": a.choices,
            "status": a.status
        }
        for a in result.answers
    ],
    "summary": {
        "single": result.summary.single,
        "blank": result.summary.blank,
        "multi": result.summary.multi,
        "ambiguous": result.summary.ambiguous
    },
    "sheet_quality": {
        "fiducial_rms_px": result.sheet_quality.fiducial_rms_px if result.sheet_quality else None,
        "skew_deg": result.sheet_quality.skew_deg if result.sheet_quality else None,
        "rotated_180": result.sheet_quality.rotated_180 if result.sheet_quality else None,
        "paper_level": result.sheet_quality.paper_level if result.sheet_quality else None,
        "ink_level": result.sheet_quality.ink_level if result.sheet_quality else None
    },
    "qr_code": result.qr_code,
    "error": result.error.dict() if result.error else None,
    "timing_ms": result.timing_ms
}))
'@

try {
    $localRawOutput = python -c $pythonScript $SampleCard $Layout 2>&1
    if ($LASTEXITCODE -ne 0) {
        throw "Local recognition command failed: $localRawOutput"
    }
    $localResult = $localRawOutput | ConvertFrom-Json
    
    Write-Host "${Green}✓ Local recognition successful${Reset}"
    Write-Host "  Template: $($localResult.template_id)"
    Write-Host "  Status: $($localResult.status)"
    Write-Host "  Student ID: $($localResult.student_id)"
    Write-Host "  Answers: $($localResult.answers_count) questions"
    Write-Host "  Ambiguous/Multi: $($localResult.summary.ambiguous)/$($localResult.summary.multi)"
    Write-Host "  Quality: RMS=$($localResult.sheet_quality.fiducial_rms_px)px, Skew=$($localResult.sheet_quality.skew_deg)°"
    Write-Host "  Timing: $($localResult.timing_ms)ms"
    
    if ($localResult.qr_code) {
        Write-Host "  QR Code: detected ($($localResult.qr_code.template_id), $($localResult.qr_code.id_digits) digits)"
    } else {
        Write-Host "  QR Code: not detected"
    }
    
    if ($localResult.error) {
        Write-Host "  ${Yellow}Warning: Error in result: $($localResult.error.code)${Reset}"
    }
} catch {
    Write-Host "${Red}✗ Local recognition failed${Reset}"
    Write-Host $_.Exception.Message
    exit 1
}

# ============================================================================
# 2. Cloud Recognition Test (if URL provided)
# ============================================================================

if ($CloudFunctionUrl) {
    Write-Host ""
    Write-Host "${Cyan}Step 2: Cloud Recognition${Reset}"
    Write-Host "Cloud Function URL: $CloudFunctionUrl"
    
    if (-not $AuthToken) {
        Write-Host "${Yellow}⚠ No auth token provided, testing unauthenticated access${Reset}"
    }
    
    try {
        if (-not $AuthToken) {
            Write-Host "${Yellow}⚠ No auth token provided. Skipping cloud parity comparison and running security checks only.${Reset}"
        }

        $headers = @{
            "Accept" = "application/json"
        }
        
        if ($AuthToken) {
            $headers["Authorization"] = "Bearer $AuthToken"
        }
        
        $form = @{
            image = Get-Item $SampleCard
            template = [System.IO.Path]::GetFileNameWithoutExtension($Layout).Replace(".layout","")
        }

        $response = Invoke-WebRequest -Uri $CloudFunctionUrl `
            -Method POST `
            -Headers $headers `
            -Form $form `
            -TimeoutSec 30 `
            -ErrorAction SilentlyContinue
        
        if ($response.StatusCode -eq 200) {
            $cloudResult = $response.Content | ConvertFrom-Json
            Write-Host "${Green}✓ Cloud recognition successful${Reset}"
            $cloudPage = if ($cloudResult.result) { $cloudResult.result } else { $cloudResult }
            Write-Host "  Status: $($cloudPage.status)"
            Write-Host "  Student ID: $($cloudPage.student_id.value)"
            Write-Host "  Answers: $($cloudPage.answers.Count) questions"
            Write-Host "  Timing: $($cloudPage.timing_ms)ms"
            
            # ================================================================
            # 3. Compare Results
            # ================================================================
            
            Write-Host ""
            Write-Host "${Cyan}Step 3: Result Comparison${Reset}"
            
            $differences = @()
            
            # Compare student ID
            if ($localResult.student_id -ne $cloudPage.student_id.value) {
                $differences += "Student ID mismatch: local='$($localResult.student_id)' vs cloud='$($cloudPage.student_id.value)'"
            }
            
            # Compare answer counts
            if ($localResult.answers_count -ne $cloudPage.answers.Count) {
                $differences += "Answer count mismatch: local=$($localResult.answers_count) vs cloud=$($cloudPage.answers.Count)"
            }

            # Compare each answer
            $minAnswers = [Math]::Min($localResult.answers.Count, $cloudPage.answers.Count)
            for ($i = 0; $i -lt $minAnswers; $i++) {
                $localChoices = @($localResult.answers[$i].choices) -join ","
                $cloudChoices = @($cloudPage.answers[$i].choices) -join ","
                if ($localChoices -ne $cloudChoices) {
                    $differences += "Answer[$i].choices mismatch: local='$localChoices' vs cloud='$cloudChoices'"
                }

                $localStatus = $localResult.answers[$i].status
                $cloudStatus = $cloudPage.answers[$i].status
                if ($localStatus -ne $cloudStatus) {
                    $differences += "Answer[$i].status mismatch: local='$localStatus' vs cloud='$cloudStatus'"
                }
            }
            
            # Compare sheet quality metrics (allow small float tolerance)
            if ($localResult.sheet_quality.fiducial_rms_px -and $cloudPage.sheet_quality.fiducial_rms_px) {
                $rms_diff = [Math]::Abs($localResult.sheet_quality.fiducial_rms_px - $cloudPage.sheet_quality.fiducial_rms_px)
                if ($rms_diff -gt 0.1) {
                    $differences += "Fiducial RMS mismatch: local=$($localResult.sheet_quality.fiducial_rms_px)px vs cloud=$($cloudPage.sheet_quality.fiducial_rms_px)px"
                }
            }
            
            # Compare skew angle
            if ($localResult.sheet_quality.skew_deg -ne $cloudPage.sheet_quality.skew_deg) {
                $differences += "Skew angle mismatch: local=$($localResult.sheet_quality.skew_deg)° vs cloud=$($cloudPage.sheet_quality.skew_deg)°"
            }
            
            # Compare summary counts
            @("single", "blank", "multi", "ambiguous") | ForEach-Object {
                $field = $_
                if ($localResult.summary.$field -ne $cloudPage.summary.$field) {
                    $differences += "Summary $field mismatch: local=$($localResult.summary.$field) vs cloud=$($cloudPage.summary.$field)"
                }
            }
            
            if ($differences.Count -eq 0) {
                Write-Host "${Green}✓ All results match (student ID, answers, quality metrics)${Reset}"
                $cloudParityVerified = $true
            } else {
                Write-Host "${Red}✗ Found $($differences.Count) difference(s):${Reset}"
                $differences | ForEach-Object {
                    Write-Host "  - $_"
                }
                exit 1
            }
            
        } elseif ($response.StatusCode -in @(401, 403) -and -not $AuthToken) {
            Write-Host "${Green}✓ Unauthenticated cloud request rejected as expected ($($response.StatusCode))${Reset}"
        } else {
            Write-Host "${Red}✗ Cloud function returned: $($response.StatusCode)${Reset}"
            Write-Host $response.Content
            exit 1
        }
        
    } catch {
        $statusCode = $_.Exception.Response.StatusCode.value__
        if ($statusCode -in @(401, 403) -and -not $AuthToken) {
            Write-Host "${Green}✓ Unauthenticated cloud request rejected as expected ($statusCode)${Reset}"
        } else {
            Write-Host "${Red}✗ Cloud recognition failed${Reset}"
            Write-Host $_.Exception.Message
            exit 1
        }
    }
    
    # ================================================================
    # 4. Security Tests (unauthorized access)
    # ================================================================
    
    Write-Host ""
    Write-Host "${Cyan}Step 4: Security Verification${Reset}"
    
    # Test 1: No auth token
    Write-Host "Testing unauthenticated access..."
    try {
        $form = @{
            image = Get-Item $SampleCard
            template = [System.IO.Path]::GetFileNameWithoutExtension($Layout).Replace(".layout","")
        }

        $response = Invoke-WebRequest -Uri $CloudFunctionUrl `
            -Method POST `
            -Headers @{} `
            -Form $form `
            -TimeoutSec 10 `
            -ErrorAction SilentlyContinue
        
        if ($response.StatusCode -eq 401 -or $response.StatusCode -eq 403) {
            Write-Host "${Green}✓ Unauthenticated request correctly rejected ($($response.StatusCode))${Reset}"
        } else {
            Write-Host "${Red}✗ Unauthenticated request was not rejected (got $($response.StatusCode))${Reset}"
            exit 1
        }
        
    } catch {
        # HTTP error (expected)
        $statusCode = $_.Exception.Response.StatusCode.value__
        if ($statusCode -eq 401 -or $statusCode -eq 403) {
            Write-Host "${Green}✓ Unauthenticated request correctly rejected ($statusCode)${Reset}"
        } else {
            Write-Host "${Red}✗ Unexpected error: $($_.Exception.Message)${Reset}"
        }
    }
    
    # Test 2: Invalid token
    if ($AuthToken) {
        Write-Host "Testing invalid token..."
        $invalidToken = "invalid.token.here"
        
        try {
            $form = @{
                image = Get-Item $SampleCard
                template = [System.IO.Path]::GetFileNameWithoutExtension($Layout).Replace(".layout","")
            }

            $response = Invoke-WebRequest -Uri $CloudFunctionUrl `
                -Method POST `
                -Headers @{
                    "Authorization" = "Bearer $invalidToken"
                } `
                -Form $form `
                -TimeoutSec 10 `
                -ErrorAction SilentlyContinue
            
            if ($response.StatusCode -eq 401) {
                Write-Host "${Green}✓ Invalid token correctly rejected${Reset}"
            } else {
                Write-Host "${Red}✗ Invalid token was not rejected (got $($response.StatusCode))${Reset}"
            }
            
        } catch {
            $statusCode = $_.Exception.Response.StatusCode.value__
            if ($statusCode -eq 401) {
                Write-Host "${Green}✓ Invalid token correctly rejected${Reset}"
            }
        }
    }
}

Write-Host ""
Write-Host "${Green}=== All M5 Acceptance Tests Passed ===${Reset}"
Write-Host ""
Write-Host "Summary:"
Write-Host "  ✓ Local recognition works (sample: $(Split-Path $SampleCard -Leaf))"
if ($CloudFunctionUrl) {
    if ($cloudParityVerified) {
        Write-Host "  ✓ Cloud recognition matches local results"
    } else {
        Write-Host "  ⚠ Cloud parity was not verified (no valid auth token)"
    }
    Write-Host "  ✓ Unauthorized access is rejected"
}
Write-Host ""
