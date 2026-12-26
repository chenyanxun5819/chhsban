"""
M10 Batch Statistics and Management Callables

Implements batch-level statistics and operations for M10:
1. get_batch_list() - Get all batches for an exam (grouped by batchLabel)
2. get_batch_detail() - Get all grades for a specific batch/class
3. get_upload_summary() - Get failed pages for a specific batch upload
4. updateBatchLabel() - Rename all results in a batch (merge if already exists)
5. retryBatchRecognition() - Re-recognize failed pages or entire batch

Data structure:
- examResults/{docId} - Individual grade records
  - docId format: {examId}_{studentId} (normal) or
                  {examId}_conflict_{batchId}_{scanSeq} (conflict) or
                  {examId}_pending_{batchId}_{scanSeq} (needs_id)
  - Fields: examId, studentId, batchId, batchLabel, scanSeq, gradeStatus, correctCount, totalCount, etc.

- examBatches/{batchId} - Batch metadata
  - Fields: batchId, examId, ownerUid, batchLabel, fileName, totalPages, failedPages[], createdAt, expireAt

Verification logic:
- TTL cleanup: Backend must filter expired records (expireAt < now()) since TTL is not guaranteed
- Statistics must satisfy: successCount + conflictCount + needsIdCount + failureCount + duplicateCount == totalPages
"""

import logging
from datetime import datetime, timezone, timedelta
from typing import Optional, Dict, Any, List
from collections import defaultdict

logger = logging.getLogger(__name__)

# TTL for record filtering (48 hours)
TTL_HOURS = 48
TTL_DELTA = timedelta(hours=TTL_HOURS)


def filter_expired_records(records: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Filter out expired records (TTL not guaranteed).
    
    Args:
        records: List of records with 'expireAt' field
        
    Returns:
        List of non-expired records
    """
    now_utc = datetime.now(timezone.utc)
    filtered = []
    
    for record in records:
        expire_at = record.get("expireAt")
        if expire_at:
            # Firestore Timestamp converts to Python datetime
            if isinstance(expire_at, str):
                expire_at = datetime.fromisoformat(expire_at.replace("Z", "+00:00"))
            if expire_at > now_utc:
                filtered.append(record)
        else:
            filtered.append(record)  # Keep records without expireAt
    
    return filtered


def get_batch_list(request) -> Dict[str, Any]:
    """Get all batches for an exam, grouped by batchLabel with aggregated statistics.
    
    Request JSON:
        {
            "examId": "exam-uuid-123"
        }
    
    Response:
        {
            "success": true,
            "batches": [
                {
                    "batchLabel": "高二甲班",
                    "batchCount": 2,              # Number of distinct batchIds for this class
                    "totalPages": 24,
                    "successCount": 20,
                    "conflictCount": 1,
                    "needsIdCount": 1,
                    "failureCount": 2,
                    "duplicateCount": 0,
                    "earliestExpireAt": "2026-11-25T...",
                    "lastUpdated": "2026-11-23T...",
                    "totalStats": 24  # Sum check: should equal totalPages
                }
            ]
        }
    """
    try:
        import firebase_admin
        from firebase_admin import firestore
        
        db = firestore.client()
        request_json = request.get_json() or {}
        exam_id = request_json.get("examId")
        
        if not exam_id:
            return {"success": False, "error": "Missing examId"}
        
        # Query all examResults and examBatches for this exam
        results_docs = db.collection("examResults").where("examId", "==", exam_id).stream()
        batches_docs = db.collection("examBatches").where("examId", "==", exam_id).stream()
        
        # Convert to lists and filter expired
        results = filter_expired_records([doc.to_dict() for doc in results_docs if doc.exists])
        batches = filter_expired_records([doc.to_dict() for doc in batches_docs if doc.exists])
        
        # Build a map: batchLabel -> batch statistics
        batch_stats = defaultdict(lambda: {
            "batchLabels": set(),
            "batchIds": set(),
            "totalPages": 0,
            "successCount": 0,
            "conflictCount": 0,
            "needsIdCount": 0,
            "failureCount": 0,
            "duplicateCount": 0,
            "earliestExpireAt": None,
            "lastUpdated": None,
        })
        
        # Count grades by batchLabel
        for result in results:
            batch_label = result.get("batchLabel", "")
            grade_status = result.get("gradeStatus", "")
            batch_id = result.get("batchId", "")
            expire_at = result.get("expireAt")
            created_at = result.get("recognitionTime") or result.get("createdAt")
            
            stats = batch_stats[batch_label]
            stats["batchLabels"].add(batch_label)
            stats["batchIds"].add(batch_id)
            
            if grade_status == "graded":
                stats["successCount"] += 1
            elif grade_status == "conflict":
                stats["conflictCount"] += 1
            elif grade_status == "needs_id":
                stats["needsIdCount"] += 1
            
            if expire_at:
                if stats["earliestExpireAt"] is None or expire_at < stats["earliestExpireAt"]:
                    stats["earliestExpireAt"] = expire_at
            
            if created_at:
                if stats["lastUpdated"] is None or created_at > stats["lastUpdated"]:
                    stats["lastUpdated"] = created_at
        
        # Count failures and duplicates from examBatches
        for batch in batches:
            batch_label = batch.get("batchLabel", "")
            total_pages = batch.get("totalPages", 0)
            failed_pages = batch.get("failedPages", [])
            expire_at = batch.get("expireAt")
            created_at = batch.get("createdAt")
            batch_id = batch.get("batchId", "")
            
            stats = batch_stats[batch_label]
            stats["batchLabels"].add(batch_label)
            stats["batchIds"].add(batch_id)
            stats["totalPages"] += total_pages
            
            # Count failures by reason
            for failed_page in failed_pages:
                reason = failed_page.get("reason", "")
                if reason == "duplicate":
                    stats["duplicateCount"] += 1
                else:  # omr_failed, low_confidence, etc.
                    stats["failureCount"] += 1
            
            if expire_at:
                if stats["earliestExpireAt"] is None or expire_at < stats["earliestExpireAt"]:
                    stats["earliestExpireAt"] = expire_at
            
            if created_at:
                if stats["lastUpdated"] is None or created_at > stats["lastUpdated"]:
                    stats["lastUpdated"] = created_at
        
        # Build response
        batch_list = []
        for batch_label, stats in batch_stats.items():
            total_stats = (stats["successCount"] + stats["conflictCount"] + 
                          stats["needsIdCount"] + stats["failureCount"] + stats["duplicateCount"])
            
            batch_list.append({
                "batchLabel": batch_label,
                "batchCount": len(stats["batchIds"]),
                "totalPages": stats["totalPages"],
                "successCount": stats["successCount"],
                "conflictCount": stats["conflictCount"],
                "needsIdCount": stats["needsIdCount"],
                "failureCount": stats["failureCount"],
                "duplicateCount": stats["duplicateCount"],
                "earliestExpireAt": stats["earliestExpireAt"].isoformat() if stats["earliestExpireAt"] else None,
                "lastUpdated": stats["lastUpdated"].isoformat() if stats["lastUpdated"] else None,
                "totalStats": total_stats,  # Verification: should equal totalPages
            })
        
        # Sort by lastUpdated descending
        batch_list.sort(key=lambda x: x["lastUpdated"] or "", reverse=True)
        
        return {
            "success": True,
            "batches": batch_list,
        }
    
    except Exception as e:
        logger.error(f"Error in get_batch_list: {e}")
        return {"success": False, "error": str(e)}


def get_batch_detail(request) -> Dict[str, Any]:
    """Get all grades for a specific batch/class (L2 results page).
    
    Request JSON:
        {
            "examId": "exam-uuid-123",
            "batchLabel": "高二甲班"
        }
    
    Response:
        {
            "success": true,
            "batchLabel": "高二甲班",
            "summary": {
                "totalPages": 24,
                "successCount": 20,
                "conflictCount": 1,
                "needsIdCount": 1,
                "failureCount": 2,
                "duplicateCount": 0,
                "totalStats": 24
            },
            "results": [
                {
                    "docId": "exam-uuid_20418",
                    "batchId": "uuid-aaa",
                    "scanSeq": 0,
                    "studentId": "20418",
                    "correctCount": 10,
                    "totalCount": 20,
                    "percentCorrect": 50.0,
                    "gradeStatus": "graded",
                    "recognitionTime": "2026-11-23T...",
                    "expireAt": "2026-11-25T..."
                }
            ]
        }
    """
    try:
        import firebase_admin
        from firebase_admin import firestore
        
        db = firestore.client()
        request_json = request.get_json() or {}
        exam_id = request_json.get("examId")
        batch_label = request_json.get("batchLabel")
        
        if not exam_id or not batch_label:
            return {"success": False, "error": "Missing examId or batchLabel"}
        
        # Query all examResults for this exam and batch
        results_docs = (db.collection("examResults")
                       .where("examId", "==", exam_id)
                       .where("batchLabel", "==", batch_label)
                       .stream())
        
        results = filter_expired_records([doc.to_dict() for doc in results_docs if doc.exists])
        
        # Build result list
        result_list = []
        stats = {
            "totalPages": 0,
            "successCount": 0,
            "conflictCount": 0,
            "needsIdCount": 0,
            "failureCount": 0,
            "duplicateCount": 0,
        }
        
        for result in results:
            grade_status = result.get("gradeStatus", "")
            correct_count = result.get("correctCount", 0)
            total_count = result.get("totalCount", 1)
            percent = (correct_count / total_count * 100) if total_count > 0 else 0.0
            
            if grade_status == "graded":
                stats["successCount"] += 1
            elif grade_status == "conflict":
                stats["conflictCount"] += 1
            elif grade_status == "needs_id":
                stats["needsIdCount"] += 1
            
            result_list.append({
                "docId": result.get("docId", ""),
                "batchId": result.get("batchId", ""),
                "scanSeq": result.get("scanSeq", 0),
                "studentId": result.get("studentId", ""),
                "correctCount": correct_count,
                "totalCount": total_count,
                "percentCorrect": round(percent, 1),
                "gradeStatus": grade_status,
                "recognitionTime": result.get("recognitionTime", "").isoformat() if result.get("recognitionTime") else None,
                "expireAt": result.get("expireAt", "").isoformat() if result.get("expireAt") else None,
            })
        
        # Query failed pages from examBatches
        batches_docs = (db.collection("examBatches")
                       .where("examId", "==", exam_id)
                       .where("batchLabel", "==", batch_label)
                       .stream())
        
        batches = filter_expired_records([doc.to_dict() for doc in batches_docs if doc.exists])
        
        for batch in batches:
            stats["totalPages"] += batch.get("totalPages", 0)
            failed_pages = batch.get("failedPages", [])
            
            for failed_page in failed_pages:
                reason = failed_page.get("reason", "")
                if reason == "duplicate":
                    stats["duplicateCount"] += 1
                else:
                    stats["failureCount"] += 1
        
        # Sort by scanSeq
        result_list.sort(key=lambda x: x["scanSeq"])
        
        total_stats = (stats["successCount"] + stats["conflictCount"] + 
                      stats["needsIdCount"] + stats["failureCount"] + stats["duplicateCount"])
        
        return {
            "success": True,
            "batchLabel": batch_label,
            "summary": {
                **stats,
                "totalStats": total_stats,
            },
            "results": result_list,
        }
    
    except Exception as e:
        logger.error(f"Error in get_batch_detail: {e}")
        return {"success": False, "error": str(e)}


def get_upload_summary(request) -> Dict[str, Any]:
    """Get upload summary (failed pages list) for a specific batch (L3).
    
    Request JSON:
        {
            "examId": "exam-uuid-123",
            "batchId": "batch-uuid-aaa"
        }
    
    Response:
        {
            "success": true,
            "totalPages": 24,
            "successCount": 20,
            "conflictCount": 1,
            "needsIdCount": 1,
            "failureCount": 2,
            "duplicateCount": 0,
            "failedPages": [
                {
                    "pageNum": 5,
                    "reason": "needs_id",
                    "prevStudentId": "20417",
                    "nextStudentId": "20419"
                }
            ]
        }
    """
    try:
        import firebase_admin
        from firebase_admin import firestore
        
        db = firestore.client()
        request_json = request.get_json() or {}
        exam_id = request_json.get("examId")
        batch_id = request_json.get("batchId")
        
        if not exam_id or not batch_id:
            return {"success": False, "error": "Missing examId or batchId"}
        
        # Get batch record
        batch_doc = db.collection("examBatches").document(batch_id).get()
        
        if not batch_doc.exists:
            return {"success": False, "error": f"Batch not found: {batch_id}"}
        
        batch = batch_doc.to_dict()
        
        # Check if batch is expired
        expire_at = batch.get("expireAt")
        if expire_at:
            now_utc = datetime.now(timezone.utc)
            if isinstance(expire_at, str):
                expire_at = datetime.fromisoformat(expire_at.replace("Z", "+00:00"))
            if expire_at < now_utc:
                return {
                    "success": False,
                    "error": f"Batch expired at {expire_at}. Original PDF no longer available."
                }
        
        # Aggregate statistics
        total_pages = batch.get("totalPages", 0)
        failed_pages = batch.get("failedPages", [])
        
        stats = {
            "totalPages": total_pages,
            "successCount": 0,
            "conflictCount": 0,
            "needsIdCount": 0,
            "failureCount": 0,
            "duplicateCount": 0,
        }
        
        for failed_page in failed_pages:
            reason = failed_page.get("reason", "")
            if reason == "duplicate":
                stats["duplicateCount"] += 1
            elif reason == "needs_id":
                stats["needsIdCount"] += 1
            elif reason == "conflict":
                stats["conflictCount"] += 1
            else:
                stats["failureCount"] += 1
        
        # Count successful grades for this batch
        results_docs = (db.collection("examResults")
                       .where("batchId", "==", batch_id)
                       .where("gradeStatus", "==", "graded")
                       .stream())
        
        results = filter_expired_records([doc.to_dict() for doc in results_docs if doc.exists])
        stats["successCount"] = len(results)
        
        # Count conflict grades
        results_docs = (db.collection("examResults")
                       .where("batchId", "==", batch_id)
                       .where("gradeStatus", "==", "conflict")
                       .stream())
        
        results = filter_expired_records([doc.to_dict() for doc in results_docs if doc.exists])
        stats["conflictCount"] = len(results)
        
        return {
            "success": True,
            **stats,
            "failedPages": failed_pages,
        }
    
    except Exception as e:
        logger.error(f"Error in get_upload_summary: {e}")
        return {"success": False, "error": str(e)}


def updateBatchLabel(request) -> Dict[str, Any]:
    """Update batch label (class name) for all results in a batch.
    
    If new label already exists for this exam, merges the two batches.
    
    Request JSON:
        {
            "examId": "exam-uuid-123",
            "oldBatchLabel": "高二甲班",
            "newBatchLabel": "高二乙班"
        }
    
    Response:
        {
            "success": true,
            "updatedCount": 42,  # Number of documents updated
            "message": "Updated 42 examResults and 2 examBatches"
        }
    """
    try:
        import firebase_admin
        from firebase_admin import firestore
        
        db = firestore.client()
        request_json = request.get_json() or {}
        exam_id = request_json.get("examId")
        old_label = request_json.get("oldBatchLabel")
        new_label = request_json.get("newBatchLabel")
        
        if not exam_id or not old_label or not new_label:
            return {"success": False, "error": "Missing examId, oldBatchLabel, or newBatchLabel"}
        
        from callables_m10 import normalizeBatchLabel
        
        old_label_norm = normalizeBatchLabel(old_label)
        new_label_norm = normalizeBatchLabel(new_label)
        
        # Update examResults
        results_docs = (db.collection("examResults")
                       .where("examId", "==", exam_id)
                       .where("batchLabel", "==", old_label_norm)
                       .stream())
        
        updated_count = 0
        for doc in results_docs:
            doc.reference.update({"batchLabel": new_label_norm})
            updated_count += 1
        
        # Update examBatches
        batches_docs = (db.collection("examBatches")
                       .where("examId", "==", exam_id)
                       .where("batchLabel", "==", old_label_norm)
                       .stream())
        
        updated_batches = 0
        for doc in batches_docs:
            doc.reference.update({"batchLabel": new_label_norm})
            updated_batches += 1
        
        logger.info(
            f"Updated batch label: examId={exam_id}, "
            f"old={old_label_norm} → new={new_label_norm}, "
            f"results={updated_count}, batches={updated_batches}"
        )
        
        return {
            "success": True,
            "updatedCount": updated_count + updated_batches,
            "message": f"Updated {updated_count} examResults and {updated_batches} examBatches",
        }
    
    except Exception as e:
        logger.error(f"Error in updateBatchLabel: {e}")
        return {"success": False, "error": str(e)}
