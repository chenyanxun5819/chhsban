/**
 * 教师工作流页面（试卷条列版）
 */

class TeacherPage {
  constructor(container, authFlow, firestore, functions) {
    this.container = container;
    this.authFlow = authFlow;
    this.firestore = firestore;
    this.functions = functions;
    this.orgId = null;
    this.orgData = null;
    this.examRecords = new Map();
    this.uploadLimits = null;
  }

  async render() {
    const user = this.authFlow.auth.currentUser;
    this.orgId = await this.authFlow.getUserOrgId();
    this.orgData = await this.loadOrgData(this.orgId);

    this.container.innerHTML = `
      <div class="page teacher-page">
        <div class="header">
          <div style="display:flex;align-items:center;justify-content:space-between;width:100%;">
            <div>
              <h1>OfficeOMR 教师工作台</h1>
              <p>${this.orgData ? this.orgData.name : "加载中..."}</p>
            </div>
            <button id="teacher-logout-btn" class="logout-btn">退出登录</button>
          </div>
        </div>

        <div class="content">
          <div style="background:#f5f5f5;padding:15px;border-radius:6px;margin-bottom:20px;">
            <div style="font-size:13px;color:#666;">
              <p>📧 邮箱: <strong>${user.email}</strong></p>
              <p>👤 角色: <strong>Teacher</strong></p>
              <p>🏢 组织: <strong>${this.orgData ? this.orgData.name : "加载中..."}</strong></p>
            </div>
          </div>

          <div style="display:flex;justify-content:space-between;align-items:center;gap:12px;margin-bottom:14px;">
            <h2 style="margin:0;">试卷列表</h2>
            <button id="new-exam-toggle-btn" style="padding:10px 14px;background:linear-gradient(135deg,#667eea 0%,#764ba2 100%);color:#fff;border:none;border-radius:6px;font-weight:600;cursor:pointer;">
              + 新增试卷
            </button>
          </div>

          <div id="page-status" style="display:none;margin-bottom:14px;padding:10px 12px;border-radius:6px;font-size:13px;"></div>

          <div id="exams-list" style="display:grid;gap:12px;">
            <div style="background:#fff;padding:14px;border:1px solid #ddd;border-radius:8px;color:#777;">加载中...</div>
          </div>
        </div>
      </div>

      <div id="new-exam-modal" style="display:none;position:fixed;inset:0;background:rgba(0,0,0,0.45);z-index:9999;padding:24px;overflow:auto;">
        <div style="max-width:760px;margin:0 auto;background:#fff;border:1px solid #ddd;border-radius:10px;padding:16px;position:relative;">
          <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;margin-bottom:10px;">
            <h3 style="margin:0;">新增试卷</h3>
            <button id="new-exam-close-btn" style="background:transparent;border:none;font-size:20px;cursor:pointer;line-height:1;">×</button>
          </div>
          <p style="font-size:12px;color:#666;margin:0 0 12px 0;">建立后资料不可修改（仅可删除）。</p>

          <label style="display:block;font-size:13px;font-weight:600;margin-bottom:6px;">试卷名称</label>
          <input id="exam-name-input" type="text" placeholder="例如：2026年期中考数学"
            style="width:100%;padding:10px;border:1px solid #ddd;border-radius:6px;margin-bottom:12px;" />

          <label style="display:block;font-size:13px;font-weight:600;margin-bottom:6px;">试卷范围</label>
          <div id="scope-group" style="display:grid;grid-template-columns:repeat(auto-fit,minmax(120px,1fr));gap:8px;margin-bottom:8px;font-size:13px;">
            <label><input type="radio" name="exam-scope" value="小考" checked /> 小考</label>
            <label><input type="radio" name="exam-scope" value="期中考" /> 期中考</label>
            <label><input type="radio" name="exam-scope" value="期初考" /> 期初考</label>
            <label><input type="radio" name="exam-scope" value="期末考" /> 期末考</label>
            <label><input type="radio" name="exam-scope" value="入学考" /> 入学考</label>
            <label><input type="radio" name="exam-scope" value="自填" /> 自行填写</label>
          </div>
          <input id="scope-custom-input" type="text" placeholder="自填试卷范围"
            style="width:100%;padding:10px;border:1px solid #ddd;border-radius:6px;margin-bottom:12px;display:none;" />

          <label style="display:block;font-size:13px;font-weight:600;margin-bottom:6px;">试卷题数（上限 100）</label>
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:10px;margin-bottom:12px;">
            <select id="question-count-select" style="padding:10px;border:1px solid #ddd;border-radius:6px;">
              <option value="10">10</option><option value="20">20</option><option value="30">30</option>
              <option value="40">40</option><option value="50">50</option><option value="60">60</option>
              <option value="70">70</option><option value="80">80</option><option value="90">90</option>
              <option value="100">100</option><option value="custom">自行填写</option>
            </select>
            <input id="question-count-custom" type="number" min="10" max="100" placeholder="输入题数"
              style="padding:10px;border:1px solid #ddd;border-radius:6px;display:none;" />
          </div>
          <p id="template-hint" style="font-size:12px;color:#666;margin:0 0 12px 0;">将自动匹配版型：10~60 → T060-A4-v1；61~100 → T100-A4-v1。</p>

          <label style="display:block;font-size:13px;font-weight:600;margin-bottom:6px;">答案数（选项数量）</label>
          <select id="option-count-select" style="width:100%;padding:10px;border:1px solid #ddd;border-radius:6px;margin-bottom:12px;">
            <option value="4">4（ABCD）</option>
            <option value="5" selected>5（ABCDE）</option>
          </select>
          <p style="font-size:12px;color:#666;margin:0 0 12px 0;">标准答案请在试卷列表中点击「输入试卷答案」设置。</p>

          <label style="display:block;font-size:13px;font-weight:600;margin-bottom:6px;">题目上传（PDF）</label>
          <input id="question-pdf-input" type="file" accept="application/pdf" />

          <div style="margin-top:14px;display:flex;gap:10px;">
            <button id="create-exam-btn" style="padding:10px 14px;background:#2e7d32;color:#fff;border:none;border-radius:6px;font-weight:600;cursor:pointer;">确定新增试卷</button>
            <button id="cancel-exam-btn" style="padding:10px 14px;background:#eee;color:#333;border:none;border-radius:6px;cursor:pointer;">取消</button>
          </div>
        </div>
      </div>

      <div id="answer-modal" style="display:none;position:fixed;inset:0;background:rgba(0,0,0,0.45);z-index:10000;padding:24px;overflow:auto;">
        <div style="max-width:760px;margin:0 auto;background:#fff;border:1px solid #ddd;border-radius:10px;padding:16px;position:relative;">
          <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;margin-bottom:10px;">
            <h3 id="answer-modal-title" style="margin:0;">输入试卷答案</h3>
            <button id="answer-modal-close-btn" style="background:transparent;border:none;font-size:20px;cursor:pointer;line-height:1;">×</button>
          </div>
          <div id="answer-modal-meta" style="font-size:12px;color:#666;margin-bottom:12px;"></div>
          <div id="answer-modal-status" style="display:none;margin-bottom:12px;padding:8px 10px;border-radius:6px;font-size:12px;"></div>

          <div id="answer-input-create-wrap">
            <div style="display:flex;gap:12px;font-size:13px;margin-bottom:8px;">
              <label><input type="radio" name="answer-input-mode" value="manual" checked /> 手动输入</label>
              <label><input type="radio" name="answer-input-mode" value="image" /> 上传已填写答案纸</label>
            </div>

            <div id="answer-input-manual-wrap" style="margin-bottom:10px;">
              <textarea id="answer-input-manual" placeholder="输入答案，逗号分隔，如：A,B,C,D..."
                style="width:100%;height:90px;padding:10px;border:1px solid #ddd;border-radius:6px;font-family:monospace;"></textarea>
            </div>
            <div id="answer-input-image-wrap" style="display:none;margin-bottom:10px;">
              <input id="answer-input-image" type="file" accept="image/*,.pdf" />
              <p style="font-size:12px;color:#666;margin-top:6px;">请上传该试卷下载得到的专属答题纸（含专属二维码）。</p>
            </div>
          </div>

          <div id="answer-correction-wrap" style="display:none;margin-bottom:10px;border:1px solid #eee;border-radius:6px;max-height:420px;overflow:auto;padding:8px;background:#fafafa;"></div>

          <div style="margin-top:14px;display:flex;gap:10px;">
            <button id="answer-save-btn" style="padding:10px 14px;background:#2e7d32;color:#fff;border:none;border-radius:6px;font-weight:600;cursor:pointer;">保存答案</button>
            <button id="answer-cancel-btn" style="padding:10px 14px;background:#eee;color:#333;border:none;border-radius:6px;cursor:pointer;">取消</button>
          </div>
        </div>
      </div>

      <div id="recognize-modal" style="display:none;position:fixed;inset:0;background:rgba(0,0,0,0.45);z-index:10000;padding:24px;overflow:auto;">
        <div style="max-width:900px;margin:0 auto;background:#fff;border:1px solid #ddd;border-radius:10px;padding:16px;position:relative;">
          <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;margin-bottom:10px;">
            <h3 id="recognize-modal-title" style="margin:0;">识别答题纸</h3>
            <button id="recognize-modal-close-btn" style="background:transparent;border:none;font-size:20px;cursor:pointer;line-height:1;">×</button>
          </div>
          <div id="recognize-modal-meta" style="font-size:12px;color:#666;margin-bottom:12px;"></div>

          <div style="margin-bottom:14px;">
            <p style="margin:0 0 8px 0;font-weight:600;">选择答题纸</p>
            <div style="display:flex;gap:8px;align-items:center;">
              <input id="recognize-modal-file-input" type="file" accept="image/*,.pdf" />
              <button id="recognize-modal-upload-btn" style="padding:8px 10px;background:#2e7d32;color:#fff;border:none;border-radius:6px;font-weight:600;cursor:pointer;">上传并识别</button>
            </div>
            <p style="font-size:12px;color:#666;margin-top:6px;">请上传该试卷下载得到的专属答题纸（含专属二维码）。扫描器连续扫描的多页 PDF 会逐页识别，结果笔数与页数相同。</p>
          </div>

          <div id="recognize-modal-status" style="display:none;margin-bottom:12px;padding:8px 10px;border-radius:6px;font-size:12px;"></div>

          <div style="margin-top:12px;">
            <p style="margin:0 0 8px 0;font-weight:600;">识别结果（24小时内）</p>
            <div id="recognize-modal-results" style="font-size:12px;color:#666;">暂无结果</div>
          </div>

          <div style="margin-top:14px;display:flex;gap:10px;">
            <button id="recognize-modal-close-action-btn" style="padding:10px 14px;background:#eee;color:#333;border:none;border-radius:6px;cursor:pointer;">关闭</button>
          </div>
        </div>
      </div>
    `;

    this.setupEventListeners();
    await this.loadExamRecords();
  }

  async loadOrgData(orgId) {
    if (!orgId) {
      return null;
    }
    try {
      const doc = await this.firestore.collection("orgs").doc(orgId).get();
      return doc.exists ? doc.data() : null;
    } catch (error) {
      console.error("Failed to load org data:", error);
      return null;
    }
  }

  /**
   * Upload limits from settings/global (admin editable, no redeploy needed).
   * Cached for the lifetime of the page.
   */
  async getUploadLimits() {
    if (this.uploadLimits) {
      return this.uploadLimits;
    }
    let maxFileMB = 15;
    try {
      const doc = await this.firestore.collection("settings").doc("global").get();
      const data = doc.exists ? doc.data() : {};
      const configured = Number(data.maxFileMB);
      if (Number.isFinite(configured) && configured > 0) {
        maxFileMB = configured;
      }
    } catch (error) {
      console.warn("Failed to load upload limits, using fallback:", error);
    }
    this.uploadLimits = { maxFileMB };
    return this.uploadLimits;
  }

  setupEventListeners() {
    this.container.querySelector("#teacher-logout-btn")
      .addEventListener("click", () => this.handleLogout());

    this.container.querySelector("#new-exam-toggle-btn")
      .addEventListener("click", () => this.toggleNewExamPanel(true));

    this.container.querySelector("#cancel-exam-btn")
      .addEventListener("click", () => this.toggleNewExamPanel(false));
    this.container.querySelector("#new-exam-close-btn")
      .addEventListener("click", () => this.toggleNewExamPanel(false));
    this.container.querySelector("#new-exam-modal")
      .addEventListener("click", (e) => {
        if (e.target.id === "new-exam-modal") {
          this.toggleNewExamPanel(false);
        }
      });

    this.container.querySelector("#question-count-select")
      .addEventListener("change", () => this.onQuestionCountModeChange());

    this.container.querySelectorAll("input[name='exam-scope']").forEach((el) => {
      el.addEventListener("change", () => this.onScopeChanged());
    });

    this.container.querySelector("#create-exam-btn")
      .addEventListener("click", () => this.handleCreateExam());

    this.container.querySelector("#answer-cancel-btn")
      .addEventListener("click", () => this.toggleAnswerModal(false));
    this.container.querySelector("#answer-modal-close-btn")
      .addEventListener("click", () => this.toggleAnswerModal(false));
    this.container.querySelector("#answer-modal")
      .addEventListener("click", (e) => {
        if (e.target.id === "answer-modal") {
          this.toggleAnswerModal(false);
        }
      });
    this.container.querySelectorAll("input[name='answer-input-mode']").forEach((el) => {
      el.addEventListener("change", () => this.onAnswerInputModeChanged());
    });
    this.container.querySelector("#answer-save-btn")
      .addEventListener("click", () => this.handleSetExamAnswerKey());

    this.container.querySelector("#recognize-modal-close-btn")
      .addEventListener("click", () => this.toggleRecognizeModal(false));
    this.container.querySelector("#recognize-modal-close-action-btn")
      .addEventListener("click", () => this.toggleRecognizeModal(false));
    this.container.querySelector("#recognize-modal")
      .addEventListener("click", (e) => {
        if (e.target.id === "recognize-modal") {
          this.toggleRecognizeModal(false);
        }
      });
    this.container.querySelector("#recognize-modal-upload-btn")
      .addEventListener("click", () => this.handleRecognizeExam());
  }

  toggleNewExamPanel(show) {
    const modal = this.container.querySelector("#new-exam-modal");
    if (!modal) {
      return;
    }
    modal.style.display = show ? "block" : "none";
    document.body.style.overflow = show ? "hidden" : "";
  }

  toggleAnswerModal(show, examId = "") {
    const modal = this.container.querySelector("#answer-modal");
    if (!modal) {
      return;
    }
    modal.dataset.examId = show ? examId : "";
    modal.dataset.mode = show ? (modal.dataset.mode || "create") : "";
    modal.style.display = show ? "block" : "none";
    document.body.style.overflow = show ? "hidden" : "";
    if (!show) {
      this.clearAnswerModalStatus();
      this.container.querySelector("#answer-modal-title").textContent = "输入试卷答案";
      this.container.querySelector("#answer-input-manual").value = "";
      this.container.querySelector("#answer-input-image").value = "";
      this.container.querySelector("#answer-input-create-wrap").style.display = "block";
      this.container.querySelector("#answer-correction-wrap").style.display = "none";
      this.container.querySelector("#answer-correction-wrap").innerHTML = "";
      this.container.querySelector("input[name='answer-input-mode'][value='manual']").checked = true;
      this.onAnswerInputModeChanged();
    }
  }

  onAnswerInputModeChanged() {
    const checked = this.container.querySelector("input[name='answer-input-mode']:checked");
    const mode = checked ? checked.value : "manual";
    this.container.querySelector("#answer-input-manual-wrap").style.display = mode === "manual" ? "block" : "none";
    this.container.querySelector("#answer-input-image-wrap").style.display = mode === "image" ? "block" : "none";
  }

  showAnswerModalStatus(message, type = "info") {
    const box = this.container.querySelector("#answer-modal-status");
    if (!box) {
      return;
    }
    box.style.display = "block";
    box.textContent = message;
    if (type === "success") {
      box.style.background = "#e8f5e9";
      box.style.color = "#2e7d32";
    } else if (type === "error") {
      box.style.background = "#ffebee";
      box.style.color = "#c62828";
    } else {
      box.style.background = "#e3f2fd";
      box.style.color = "#1565c0";
    }
  }

  clearAnswerModalStatus() {
    const box = this.container.querySelector("#answer-modal-status");
    if (!box) {
      return;
    }
    box.style.display = "none";
    box.textContent = "";
  }

  onScopeChanged() {
    const scope = this.getSelectedScope();
    const custom = this.container.querySelector("#scope-custom-input");
    custom.style.display = scope === "自填" ? "block" : "none";
  }

  onQuestionCountModeChange() {
    const mode = this.container.querySelector("#question-count-select").value;
    const customInput = this.container.querySelector("#question-count-custom");
    customInput.style.display = mode === "custom" ? "block" : "none";
  }

  getSelectedScope() {
    const checked = this.container.querySelector("input[name='exam-scope']:checked");
    return checked ? checked.value : "";
  }

  parseQuestionCount() {
    const selectValue = this.container.querySelector("#question-count-select").value;
    const raw = selectValue === "custom"
      ? this.container.querySelector("#question-count-custom").value
      : selectValue;
    const count = Number(raw);
    if (!Number.isInteger(count) || count < 10 || count > 100) {
      throw new Error("试卷题数必须是 10~100 的整数");
    }
    return count;
  }

  getOptionCount() {
    return Number(this.container.querySelector("#option-count-select").value || 5);
  }

  showPageStatus(message, type = "info") {
    const box = this.container.querySelector("#page-status");
    box.textContent = message;
    box.style.display = "block";
    if (type === "success") {
      box.style.background = "#e8f5e9";
      box.style.color = "#2e7d32";
    } else if (type === "error") {
      box.style.background = "#ffebee";
      box.style.color = "#c62828";
    } else {
      box.style.background = "#e3f2fd";
      box.style.color = "#1565c0";
    }
  }

  clearPageStatus() {
    const box = this.container.querySelector("#page-status");
    box.style.display = "none";
    box.textContent = "";
  }

  async handleCreateExam() {
    try {
      this.showPageStatus("⏳ 正在建立试卷...", "info");
      const m7Service = window.app?.m7Service;
      if (!m7Service) {
        throw new Error("M7Service 未初始化");
      }

      const examName = (this.container.querySelector("#exam-name-input").value || "").trim();
      if (!examName) {
        throw new Error("请输入试卷名称");
      }

      const examScope = this.getSelectedScope();
      const scopeCustom = (this.container.querySelector("#scope-custom-input").value || "").trim();
      if (examScope === "自填" && !scopeCustom) {
        throw new Error("选择自填时，请输入试卷范围");
      }

      const questionCount = this.parseQuestionCount();
      const optionCount = this.getOptionCount();

      const questionPdfInput = this.container.querySelector("#question-pdf-input");
      if (!questionPdfInput.files || questionPdfInput.files.length === 0) {
        throw new Error("请上传题目 PDF");
      }
      const questionPdfFile = questionPdfInput.files[0];
      if (questionPdfFile.type !== "application/pdf") {
        throw new Error("题目上传仅支持 PDF");
      }
      const questionPdfData = await m7Service.blobToBase64(questionPdfFile);

      const payload = {
        examName,
        examScope,
        scopeCustom,
        questionCount,
        optionCount,
        questionPdfData,
      };

      const result = await m7Service.createExamRecord(payload);
      if (!result.success) {
        throw new Error(result.error || "建立试卷失败");
      }

      this.showPageStatus("✅ 试卷建立成功，请先下载专属答题纸并在列表中输入标准答案", "success");
      this.resetCreateExamForm();
      this.toggleNewExamPanel(false);
      await this.loadExamRecords();
    } catch (error) {
      console.error("Create exam failed:", error);
      this.showPageStatus(`❌ ${error.message}`, "error");
    }
  }

  resetCreateExamForm() {
    this.container.querySelector("#exam-name-input").value = "";
    this.container.querySelector("#scope-custom-input").value = "";
    this.container.querySelector("#scope-custom-input").style.display = "none";
    this.container.querySelector("input[name='exam-scope'][value='小考']").checked = true;
    this.container.querySelector("#question-count-select").value = "10";
    this.container.querySelector("#question-count-custom").value = "";
    this.container.querySelector("#question-count-custom").style.display = "none";
    this.container.querySelector("#option-count-select").value = "5";
    this.container.querySelector("#question-pdf-input").value = "";
  }

  formatScope(exam) {
    if (exam.examScope === "自填") {
      return exam.scopeCustom || "自填";
    }
    return exam.examScope || "-";
  }

  formatTime(raw) {
    try {
      if (!raw) {
        return "-";
      }
      if (raw.toDate) {
        return raw.toDate().toLocaleString("zh-CN");
      }
      return new Date(raw).toLocaleString("zh-CN");
    } catch (_) {
      return "-";
    }
  }

  renderExamsList(exams) {
    this.examRecords.clear();
    exams.forEach((exam) => this.examRecords.set(exam.examId, exam));
    const list = this.container.querySelector("#exams-list");
    if (!exams.length) {
      list.innerHTML = `
        <div style="background:#fff;padding:14px;border:1px solid #ddd;border-radius:8px;color:#777;">
          暂无试卷，请先点击「新增试卷」。
        </div>
      `;
      return;
    }

    list.innerHTML = exams.map((exam) => `
      <div class="exam-card" data-exam-id="${exam.examId}" style="background:#fff;border:1px solid #ddd;border-radius:8px;padding:14px;">
        <div style="display:flex;justify-content:space-between;gap:12px;align-items:flex-start;flex-wrap:wrap;">
          <div>
            <h3 style="margin:0 0 6px 0;">${exam.examName || "未命名试卷"}</h3>
            <p style="margin:0;font-size:12px;color:#666;">范围：${this.formatScope(exam)} ｜ 题数：${exam.questionCount} ｜ 模板：${exam.templateId}</p>
            <p style="margin:4px 0 0 0;font-size:12px;color:#666;">建立时间：${this.formatTime(exam.createdAt)} ｜ 选项：${Number(exam.optionCount) === 4 ? "ABCD" : "ABCDE"} ｜ 答案数：${exam.answerCount || 0}</p>
            <p style="margin:4px 0 0 0;font-size:12px;color:${exam.hasAnswerKey ? "#2e7d32" : "#c62828"};">状态：${exam.hasAnswerKey ? "✅ 已输入标准答案" : "⚠️ 尚未输入标准答案"}</p>
          </div>
          <div style="display:flex;gap:8px;flex-wrap:wrap;">
            <button class="download-exam-btn" data-exam-id="${exam.examId}" style="padding:8px 10px;border:none;border-radius:6px;background:#1565c0;color:#fff;cursor:pointer;">下载答题纸</button>
            <button class="input-answer-btn" data-exam-id="${exam.examId}" style="padding:8px 10px;border:none;border-radius:6px;background:#ef6c00;color:#fff;cursor:pointer;">${exam.hasAnswerKey ? "修正试卷答案" : "输入试卷答案"}</button>
            <button class="recognize-sheet-btn" data-exam-id="${exam.examId}" style="padding:8px 10px;border:none;border-radius:6px;background:#2e7d32;color:#fff;cursor:pointer;${exam.hasAnswerKey ? "" : "opacity:0.6;"}" ${exam.hasAnswerKey ? "" : "disabled"}>识别答题纸</button>
            <button class="delete-exam-btn" data-exam-id="${exam.examId}" style="padding:8px 10px;border:none;border-radius:6px;background:#c62828;color:#fff;cursor:pointer;">删除</button>
          </div>
        </div>

        <div class="exam-status" data-exam-id="${exam.examId}" style="display:none;margin-top:12px;padding:8px;border-radius:6px;font-size:12px;"></div>
      </div>
    `).join("");

    list.querySelectorAll(".download-exam-btn").forEach((btn) => {
      btn.addEventListener("click", () => this.handleDownloadExamSheet(btn.dataset.examId));
    });
    list.querySelectorAll(".input-answer-btn").forEach((btn) => {
      btn.addEventListener("click", () => this.openAnswerModal(btn.dataset.examId));
    });
    list.querySelectorAll(".recognize-sheet-btn").forEach((btn) => {
      btn.addEventListener("click", () => this.openRecognizeModal(btn.dataset.examId));
    });
    list.querySelectorAll(".delete-exam-btn").forEach((btn) => {
      btn.addEventListener("click", () => this.handleDeleteExam(btn.dataset.examId));
    });
  }

  openAnswerModal(examId) {
    const exam = this.examRecords.get(examId);
    if (!exam) {
      this.showPageStatus("❌ 找不到试卷资料，请刷新后重试", "error");
      return;
    }
    const isCorrection = Boolean(exam.hasAnswerKey);
    const meta = this.container.querySelector("#answer-modal-meta");
    const title = this.container.querySelector("#answer-modal-title");
    const createWrap = this.container.querySelector("#answer-input-create-wrap");
    const correctionWrap = this.container.querySelector("#answer-correction-wrap");
    title.textContent = isCorrection ? "修正试卷答案" : "输入试卷答案";
    meta.textContent = `试卷：${exam.examName} ｜ 题数：${exam.questionCount} ｜ 选项：${Number(exam.optionCount) === 4 ? "ABCD" : "ABCDE"}`;
    createWrap.style.display = isCorrection ? "none" : "block";
    correctionWrap.style.display = isCorrection ? "block" : "none";
    if (isCorrection) {
      this.renderAnswerCorrectionEditor(exam);
    }
    const modal = this.container.querySelector("#answer-modal");
    modal.dataset.mode = isCorrection ? "correction" : "create";
    this.toggleAnswerModal(true, examId);
  }

  parseAnswerInputManual() {
    const raw = this.container.querySelector("#answer-input-manual").value || "";
    return raw
      .split(",")
      .map((v) => v.trim().toUpperCase())
      .filter((v) => v.length > 0);
  }

  getAllowedAnswerOptions(optionCount) {
    return Number(optionCount) === 4
      ? ["A", "B", "C", "D"]
      : ["A", "B", "C", "D", "E"];
  }

  renderAnswerCorrectionEditor(exam) {
    const wrap = this.container.querySelector("#answer-correction-wrap");
    const questionCount = Number(exam.questionCount || 0);
    const answers = Array.isArray(exam.answerList) ? exam.answerList : [];
    const options = this.getAllowedAnswerOptions(exam.optionCount);

    wrap.innerHTML = Array.from({ length: questionCount }, (_, idx) => {
      const qNo = idx + 1;
      const original = (answers[idx] || "").toString().trim().toUpperCase();
      const radioName = `answer-correction-q-${idx}`;
      const radios = options.map((choice) => `
        <label style="margin-right:10px;">
          <input type="radio" name="${radioName}" value="${choice}" ${choice === original ? "checked" : ""} />
          ${choice}
        </label>
      `).join("");
      return `
        <div style="padding:8px;border-bottom:1px solid #eee;" data-question-index="${idx}" data-original-answer="${original}">
          <div style="display:flex;align-items:center;gap:0;flex-wrap:wrap;">
            <strong style="margin-right:48px;">第 ${qNo} 题</strong>
            <span class="answer-correction-label" data-question-index="${idx}" style="font-size:12px;color:#2e7d32;margin-right:48px;">答案：${original || "-"}</span>
            <div style="font-size:13px;display:flex;gap:12px;">${radios}</div>
          </div>
        </div>
      `;
    }).join("");

    for (let idx = 0; idx < questionCount; idx += 1) {
      const radioName = `answer-correction-q-${idx}`;
      wrap.querySelectorAll(`input[name='${radioName}']`).forEach((input) => {
        input.addEventListener("change", () => this.updateCorrectionLabel(idx));
      });
      this.updateCorrectionLabel(idx);
    }
  }

  updateCorrectionLabel(index) {
    const wrap = this.container.querySelector("#answer-correction-wrap");
    const row = wrap.querySelector(`[data-question-index='${index}']`);
    const label = wrap.querySelector(`.answer-correction-label[data-question-index='${index}']`);
    if (!row || !label) {
      return;
    }
    const original = (row.dataset.originalAnswer || "").toUpperCase();
    const checked = wrap.querySelector(`input[name='answer-correction-q-${index}']:checked`);
    const selected = checked ? checked.value : "";
    label.textContent = `答案：${selected || "-"}`;
    label.style.color = selected && selected === original ? "#2e7d32" : "#c62828";
  }

  collectCorrectionAnswers(exam) {
    const wrap = this.container.querySelector("#answer-correction-wrap");
    const questionCount = Number(exam.questionCount || 0);
    const allowed = this.getAllowedAnswerOptions(exam.optionCount);
    const answers = [];
    for (let idx = 0; idx < questionCount; idx += 1) {
      const checked = wrap.querySelector(`input[name='answer-correction-q-${idx}']:checked`);
      const selected = checked ? checked.value : "";
      if (!selected) {
        throw new Error(`第 ${idx + 1} 题尚未选择答案`);
      }
      if (!allowed.includes(selected)) {
        throw new Error(`第 ${idx + 1} 题答案 ${selected} 不合法`);
      }
      answers.push(selected);
    }
    return answers;
  }

  async handleSetExamAnswerKey() {
    const modal = this.container.querySelector("#answer-modal");
    const examId = modal?.dataset?.examId;
    const exam = this.examRecords.get(examId);
    if (!examId || !exam) {
      this.showPageStatus("❌ 试卷资料不存在，请刷新页面重试", "error");
      return;
    }
    const m7Service = window.app?.m7Service;
    if (!m7Service) {
      this.showPageStatus("❌ M7Service 未初始化", "error");
      return;
    }

    try {
      const mode = modal.dataset.mode || "create";
      const payload = { examId };
      if (mode === "correction") {
        payload.answerMode = "manual";
        payload.allowUpdate = true;
        payload.answers = this.collectCorrectionAnswers(exam);
      } else {
        const checked = this.container.querySelector("input[name='answer-input-mode']:checked");
        const inputMode = checked ? checked.value : "manual";
        payload.answerMode = inputMode;
        if (inputMode === "manual") {
          const answers = this.parseAnswerInputManual();
          if (answers.length !== Number(exam.questionCount)) {
            throw new Error(`答案题数 (${answers.length}) 与试卷题数 (${exam.questionCount}) 不一致`);
          }
          const allowed = this.getAllowedAnswerOptions(exam.optionCount);
          const invalid = answers.find((a) => !allowed.includes(a));
          if (invalid) {
            throw new Error(`答案 ${invalid} 不合法；此试卷选项为 ${allowed.join("")}`);
          }
          payload.answers = answers;
        } else {
          const fileInput = this.container.querySelector("#answer-input-image");
          if (!fileInput.files || fileInput.files.length === 0) {
            throw new Error("请选择已填写标准答案的专属答题纸");
          }
          payload.answerImageBlob = fileInput.files[0];
        }
      }

      this.showAnswerModalStatus(mode === "correction" ? "⏳ 正在修正试卷答案..." : "⏳ 正在保存试卷答案...", "info");
      const result = await m7Service.setExamAnswerKey(payload);
      if (!result.success) {
        throw new Error(result.error || "保存答案失败");
      }

      this.showAnswerModalStatus(mode === "correction" ? "✅ 试卷答案修正成功" : "✅ 试卷答案保存成功", "success");
      this.toggleAnswerModal(false);
      this.showPageStatus(mode === "correction" ? "✅ 试卷答案修正成功" : "✅ 试卷答案保存成功", "success");
      await this.loadExamRecords();
    } catch (error) {
      console.error("Set exam answer key failed:", error);
      this.showAnswerModalStatus(`❌ 保存答案失败：${error.message}`, "error");
    }
  }

  setExamStatus(examId, message, type = "info") {
    const box = this.container.querySelector(`.exam-status[data-exam-id="${examId}"]`);
    if (!box) {
      return;
    }
    box.style.display = "block";
    box.textContent = message;
    if (type === "success") {
      box.style.background = "#e8f5e9";
      box.style.color = "#2e7d32";
    } else if (type === "error") {
      box.style.background = "#ffebee";
      box.style.color = "#c62828";
    } else {
      box.style.background = "#e3f2fd";
      box.style.color = "#1565c0";
    }
  }

  async loadExamRecords() {
    const m7Service = window.app?.m7Service;
    if (!m7Service) {
      this.showPageStatus("❌ M7Service 未初始化", "error");
      return;
    }
    try {
      const result = await m7Service.listExamRecords();
      if (!result.success) {
        throw new Error(result.error || "加载试卷失败");
      }
      this.renderExamsList(result.data?.exams || []);
    } catch (error) {
      console.error("Load exam list failed:", error);
      this.container.querySelector("#exams-list").innerHTML = `
        <div style="background:#fff;padding:14px;border:1px solid #ddd;border-radius:8px;color:#c62828;">
          加载失败：${error.message}
        </div>
      `;
    }
  }

  async handleDeleteExam(examId) {
    if (!confirm("确认删除此试卷？删除后无法恢复。")) {
      return;
    }
    const m7Service = window.app?.m7Service;
    try {
      const result = await m7Service.deleteExamRecord(examId);
      if (!result.success) {
        throw new Error(result.error || "删除失败");
      }
      this.showPageStatus("✅ 试卷已删除", "success");
      await this.loadExamRecords();
    } catch (error) {
      console.error("Delete exam failed:", error);
      this.showPageStatus(`❌ 删除失败：${error.message}`, "error");
    }
  }

  toggleRecognizeModal(show, examId = "") {
    const modal = this.container.querySelector("#recognize-modal");
    if (!modal) {
      return;
    }
    modal.dataset.examId = show ? examId : "";
    modal.style.display = show ? "block" : "none";
    document.body.style.overflow = show ? "hidden" : "";
    if (!show) {
      this.clearRecognizeModalStatus();
      this.container.querySelector("#recognize-modal-file-input").value = "";
    }
  }

  openRecognizeModal(examId) {
    const exam = this.examRecords.get(examId);
    if (!exam) {
      this.showPageStatus("❌ 找不到试卷资料，请刷新后重试", "error");
      return;
    }
    if (!exam.hasAnswerKey) {
      this.showPageStatus("❌ 请先为此试卷输入标准答案", "error");
      return;
    }
    const meta = this.container.querySelector("#recognize-modal-meta");
    meta.textContent = `试卷：${exam.examName} ｜ 题数：${exam.questionCount} ｜ 选项：${Number(exam.optionCount) === 4 ? "ABCD" : "ABCDE"}`;
    this.toggleRecognizeModal(true, examId);
    this.loadRecognizeResults(examId);
  }

  showRecognizeModalStatus(message, type = "info") {
    const box = this.container.querySelector("#recognize-modal-status");
    if (!box) {
      return;
    }
    box.style.display = "block";
    box.textContent = message;
    if (type === "success") {
      box.style.background = "#e8f5e9";
      box.style.color = "#2e7d32";
    } else if (type === "error") {
      box.style.background = "#ffebee";
      box.style.color = "#c62828";
    } else {
      box.style.background = "#e3f2fd";
      box.style.color = "#1565c0";
    }
  }

  clearRecognizeModalStatus() {
    const box = this.container.querySelector("#recognize-modal-status");
    if (!box) {
      return;
    }
    box.style.display = "none";
    box.textContent = "";
  }

  async loadRecognizeResults(examId) {
    const m7Service = window.app?.m7Service;
    const wrap = this.container.querySelector("#recognize-modal-results");
    if (!wrap) {
      return;
    }
    wrap.innerHTML = `<div style="font-size:12px;color:#666;">加载中...</div>`;
    try {
      const result = await m7Service.getExamResults(examId);
      if (!result.success) {
        throw new Error(result.error || "读取结果失败");
      }
      const rows = result.data?.results || [];
      if (!rows.length) {
        wrap.innerHTML = `<div style="font-size:12px;color:#666;">暂无 24 小时内识别结果。</div>`;
        return;
      }

      // Check for duplicate student IDs
      const studentIds = rows.map(r => r.studentId);
      const duplicates = studentIds.filter((id, idx) => studentIds.indexOf(id) !== idx);
      let warningHtml = "";
      if (duplicates.length > 0) {
        const uniqueDuplicates = [...new Set(duplicates)];
        warningHtml = `<div style="background:#fff3cd;color:#856404;border:1px solid #ffc107;border-radius:6px;padding:8px;margin-bottom:12px;font-size:12px;">⚠️ 警示：学号 ${uniqueDuplicates.join(", ")} 出现重覆。</div>`;
      }

      const summaryHtml = `<div style="font-size:12px;color:#666;margin-bottom:8px;">共 ${rows.length} 笔识别结果。</div>`;

      wrap.innerHTML = summaryHtml + warningHtml + `
        <div style="border:1px solid #eee;border-radius:6px;overflow:auto;">
          <table style="width:100%;border-collapse:collapse;font-size:12px;">
            <thead>
              <tr style="background:#fafafa;">
                <th style="padding:8px;border-bottom:1px solid #eee;text-align:left;">页序</th>
                <th style="padding:8px;border-bottom:1px solid #eee;text-align:left;">学号</th>
                <th style="padding:8px;border-bottom:1px solid #eee;text-align:left;">正确</th>
                <th style="padding:8px;border-bottom:1px solid #eee;text-align:left;">错误</th>
                <th style="padding:8px;border-bottom:1px solid #eee;text-align:left;">空白</th>
                <th style="padding:8px;border-bottom:1px solid #eee;text-align:left;">分数</th>
                <th style="padding:8px;border-bottom:1px solid #eee;text-align:left;">识别时间</th>
                <th style="padding:8px;border-bottom:1px solid #eee;text-align:left;">到期时间</th>
              </tr>
            </thead>
            <tbody>
              ${rows.map((row) => `
                <tr>
                  <td style="padding:8px;border-bottom:1px solid #f2f2f2;">${row.pageIndex != null ? Number(row.pageIndex) + 1 : "-"}</td>
                  <td style="padding:8px;border-bottom:1px solid #f2f2f2;">${row.studentId || "-"}</td>
                  <td style="padding:8px;border-bottom:1px solid #f2f2f2;">${row.correctCount ?? "-"}</td>
                  <td style="padding:8px;border-bottom:1px solid #f2f2f2;">${row.wrongCount ?? "-"}</td>
                  <td style="padding:8px;border-bottom:1px solid #f2f2f2;">${row.blankCount ?? "-"}</td>
                  <td style="padding:8px;border-bottom:1px solid #f2f2f2;">${row.score ?? "-"}</td>
                  <td style="padding:8px;border-bottom:1px solid #f2f2f2;">${this.formatTime(row.createdAt)}</td>
                  <td style="padding:8px;border-bottom:1px solid #f2f2f2;">${this.formatTime(row.expiresAt)}</td>
                </tr>
              `).join("")}
            </tbody>
          </table>
        </div>
      `;
    } catch (error) {
      console.error("Load recognize results failed:", error);
      wrap.innerHTML = `<div style="font-size:12px;color:#c62828;">读取失败：${error.message}</div>`;
    }
  }

  async handleRecognizeExam() {
    const modal = this.container.querySelector("#recognize-modal");
    const examId = modal?.dataset?.examId;
    if (!examId) {
      return;
    }
    const m7Service = window.app?.m7Service;
    const input = this.container.querySelector("#recognize-modal-file-input");
    if (!input || !input.files || input.files.length === 0) {
      this.showRecognizeModalStatus("❌ 请先选择要上传的学生答题纸", "error");
      return;
    }
    const file = input.files[0];
    const limits = await this.getUploadLimits();
    const sizeMB = file.size / (1024 * 1024);
    if (sizeMB > limits.maxFileMB) {
      this.showRecognizeModalStatus(
        `❌ 档案大小 ${sizeMB.toFixed(1)} MB 超过上限 ${limits.maxFileMB} MB，请先拆分成较小的档案（上限可由管理者调整）`,
        "error",
      );
      return;
    }
    try {
      this.showRecognizeModalStatus("⏳ 识别中...（多页 PDF 会逐页处理）", "info");
      const result = await m7Service.recognizeExamSheet(examId, file);
      if (!result.success) {
        throw new Error(result.error || "识别失败");
      }
      const data = result.data || {};
      const pageCount = Number(data.pageCount ?? (data.results ? data.results.length : 1));
      const recognizedCount = Number(
        data.recognizedCount ?? (data.results ? data.results.length : 1),
      );
      const failures = Array.isArray(data.failures) ? data.failures : [];
      let message = `✅ 识别完成：共 ${pageCount} 页，成功 ${recognizedCount} 页`;
      if (failures.length) {
        const pages = failures
          .map((f) => `第 ${Number(f.pageIndex) + 1} 页`)
          .join("、");
        message += `，失败 ${failures.length} 页（${pages}）`;
      }
      this.showRecognizeModalStatus(message, failures.length ? "info" : "success");
      input.value = "";
      await this.loadRecognizeResults(examId);
    } catch (error) {
      console.error("Recognize exam sheet failed:", error);
      this.showRecognizeModalStatus(`❌ 识别失败：${error.message}`, "error");
    }
  }

  async handleDownloadExamSheet(examId) {
    const m7Service = window.app?.m7Service;
    try {
      this.showPageStatus("⏳ 正在生成答题纸...", "info");
      const result = await m7Service.downloadExamSheetPdf(examId);
      if (!result.success) {
        throw new Error(result.error || "下载失败");
      }
      const b64 = result.data?.pdfBase64;
      if (!b64) {
        throw new Error("服务端未返回 PDF");
      }

      const byteChars = atob(b64);
      const byteNums = new Array(byteChars.length);
      for (let i = 0; i < byteChars.length; i += 1) {
        byteNums[i] = byteChars.charCodeAt(i);
      }
      const pdfBlob = new Blob([new Uint8Array(byteNums)], { type: "application/pdf" });
      const url = URL.createObjectURL(pdfBlob);
      const a = document.createElement("a");
      a.href = url;
      a.download = result.data?.fileName || "exam-sheet.pdf";
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
      this.showPageStatus("✅ 答题纸已下载", "success");
    } catch (error) {
      console.error("Download exam sheet failed:", error);
      this.showPageStatus(`❌ 下载失败：${error.message}`, "error");
    }
  }

  async handleLogout() {
    try {
      await this.authFlow.logout();
    } catch (error) {
      console.error("❌ Logout failed:", error);
      alert(`登出失败: ${error.message}`);
    }
  }
}
