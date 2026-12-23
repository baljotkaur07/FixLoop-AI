
document.addEventListener("DOMContentLoaded", () => {
    "use strict";

    // ==========================================
    // CONFIGURATION
    // ==========================================

    const API_BASE = window.location.origin;
    const MAX_FILE_SIZE = 20 * 1024 * 1024;
    const POLL_INTERVAL = 3000;
    const MAX_POLL_ATTEMPTS = 200;

    let selectedFile = null;
    let uploadId = null;

    let analysisData = null;
    let diagnosisData = null;
    let testData = null;
    let repairData = null;

    let currentIssues = [];
    let currentSuggestions = [];
    let activeFilter = "all";
    let activeSuggestion = null;

    const $ = id => document.getElementById(id);

    const elements = {
        backendStatus: $("backendStatus"),
        projectFile: $("projectFile"),
        browseBtn: $("browseBtn"),
        dropZone: $("dropZone"),
        fileInfo: $("fileInfo"),
        fileName: $("fileName"),
        fileSize: $("fileSize"),
        removeFileBtn: $("removeFileBtn"),
        uploadBtn: $("uploadBtn"),
        uploadStatus: $("uploadStatus"),
        importState: $("importState"),
        loadedProject: $("loadedProject"),
        loadedProjectName: $("loadedProjectName"),
        loadedProjectId: $("loadedProjectId"),
        analyzeBtn: $("analyzeBtn"),
        analysisState: $("analysisState"),
        analysisOutput: $("analysisOutput"),
        pythonFileCount: $("pythonFileCount"),
        issueCount: $("issueCount"),
        overviewState: $("overviewState"),
        issueSummary: $("issueSummary"),
        issueList: $("issueList"),
        downloadReportBtn: $("downloadReportBtn"),
        copyAnalysisBtn: $("copyAnalysisBtn"),
        testBtn: $("testBtn"),
        testState: $("testState"),
        testOutput: $("testOutput"),
        totalTestCount: $("totalTestCount"),
        testPassedInline: $("testPassedInline"),
        testFailedInline: $("testFailedInline"),
        testSkippedInline: $("testSkippedInline"),
        testSummary: $("testSummary"),
        testFiles: $("testFiles"),
        copyTestBtn: $("copyTestBtn"),
        repairState: $("repairState"),
        repairOutput: $("repairOutput"),
        repairFile: $("repairFile"),
        originalCode: $("originalCode"),
        replacementCode: $("replacementCode"),
        clearPatchBtn: $("clearPatchBtn"),
        compareBtn: $("compareBtn"),
        applyFixBtn: $("applyFixBtn"),
        diffView: $("diffView"),
        patchFeedback: $("patchFeedback"),
        message: $("message")
    };

    // ==========================================
    // GENERAL HELPERS
    // ==========================================

    function escapeHTML(value) {
        return String(value ?? "").replace(/[&<>"']/g, char => {
            const map = {
                "&": "&amp;",
                "<": "&lt;",
                ">": "&gt;",
                '"': "&quot;",
                "'": "&#039;"
            };

            return map[char];
        });
    }

    function formatSize(bytes) {
        if (bytes < 1024) return `${bytes} B`;

        if (bytes < 1024 * 1024) {
            return `${(bytes / 1024).toFixed(1)} KB`;
        }

        return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
    }

    function showMessage(message, type = "info") {
        if (!elements.message) return;

        elements.message.textContent = message;
        elements.message.className = `global-message ${type}`;
    }

    function clearMessage() {
        if (!elements.message) return;

        elements.message.textContent = "";
        elements.message.className = "global-message";
    }

    function setWorkflowState(element, state, type = "") {
        if (!element) return;

        element.textContent = state;
        element.className = "step-state";

        if (type) element.classList.add(type);
    }

    function setButtonLoading(button, loading, text) {
        if (!button) return;

        if (loading) {
            if (!button.dataset.originalHTML) {
                button.dataset.originalHTML = button.innerHTML;
            }

            button.disabled = true;

            if (text) button.textContent = text;
        } else {
            if (button.dataset.originalHTML) {
                button.innerHTML = button.dataset.originalHTML;
                delete button.dataset.originalHTML;
            }
        }
    }

    function setFeedback(message, type = "info") {
        if (!elements.patchFeedback) return;

        elements.patchFeedback.textContent = message;

        elements.patchFeedback.style.color =
            type === "success" ? "var(--green)" :
            type === "error" ? "var(--red)" :
            "var(--muted)";
    }

    function setEmptyState(element, message) {
        if (!element) return;

        element.innerHTML = `
            <div class="empty-state">
                ${escapeHTML(message)}
            </div>
        `;
    }

    function safeArray(value) {
        return Array.isArray(value) ? value : [];
    }

    function firstArray(...values) {
        return values.find(Array.isArray) || [];
    }

    function delay(milliseconds) {
        return new Promise(resolve => {
            setTimeout(resolve, milliseconds);
        });
    }

    // ==========================================
    // API REQUEST
    // ==========================================

    async function apiRequest(endpoint, options = {}) {
        const response = await fetch(`${API_BASE}${endpoint}`, {
            ...options
        });

        let data;

        try {
            data = await response.json();
        } catch {
            throw new Error(
                `Server returned an invalid response (${response.status}).`
            );
        }

        if (!response.ok || data.success === false) {
            throw new Error(
                data.message ||
                data.error ||
                data.stderr ||
                `Request failed (${response.status})`
            );
        }

        return data;
    }

    // ==========================================
    // PROJECT STATE
    // ==========================================

    function enableProjectActions(enabled) {
        if (elements.analyzeBtn) {
            elements.analyzeBtn.disabled = !enabled;
        }

        if (elements.testBtn) {
            elements.testBtn.disabled = !enabled;
        }

        if (elements.applyFixBtn) {
            elements.applyFixBtn.disabled = true;
        }
    }

    function resetProjectResults() {
        analysisData = null;
        diagnosisData = null;
        testData = null;
        repairData = null;

        currentIssues = [];
        currentSuggestions = [];
        activeSuggestion = null;

        if (elements.analysisOutput) {
            elements.analysisOutput.hidden = true;
            elements.analysisOutput.innerHTML = "";
        }

        if (elements.testOutput) {
            elements.testOutput.hidden = true;
            elements.testOutput.textContent = "";
        }

        if (elements.pythonFileCount) {
            elements.pythonFileCount.textContent = "—";
        }

        if (elements.issueCount) {
            elements.issueCount.textContent = "—";
        }

        if (elements.overviewState) {
            elements.overviewState.textContent = "—";
        }

        if (elements.totalTestCount) {
            elements.totalTestCount.textContent = "—";
        }

        if (elements.testPassedInline) {
            elements.testPassedInline.textContent = "—";
        }

        if (elements.testFailedInline) {
            elements.testFailedInline.textContent = "—";
        }

        if (elements.testSkippedInline) {
            elements.testSkippedInline.textContent = "—";
        }

        if (elements.downloadReportBtn) {
            elements.downloadReportBtn.disabled = true;
        }

        if (elements.copyAnalysisBtn) {
            elements.copyAnalysisBtn.disabled = true;
        }

        if (elements.copyTestBtn) {
            elements.copyTestBtn.disabled = true;
        }

        setEmptyState(elements.issueList,
            "Analysis findings will appear here.");

        setEmptyState(elements.testFiles,
            "Test execution results will appear here.");

        setEmptyState(elements.repairOutput,
            "Run project tests to view repair suggestions.");

        setWorkflowState(elements.analysisState, "Not started");
        setWorkflowState(elements.testState, "Not started");
        setWorkflowState(elements.repairState, "Not started");

        clearPatchEditor();
    }

    // ==========================================
    // BACKEND HEALTH
    // ==========================================

    async function checkBackend() {
        try {
            const data = await apiRequest("/health");

            if (elements.backendStatus) {
                elements.backendStatus.textContent =
                    data.status === "healthy"
                        ? "Backend connected"
                        : "Backend available";
            }

        } catch (error) {
            if (elements.backendStatus) {
                elements.backendStatus.textContent =
                    "Backend unavailable";
            }

            console.error("Backend health check:", error);
        }
    }

    // ==========================================
    // FILE SELECTION
    // ==========================================

    function selectFile(file) {
        clearMessage();

        if (!file) return;

        if (!file.name.toLowerCase().endsWith(".zip")) {
            showMessage("Please select a ZIP archive.", "error");
            return;
        }

        if (file.size === 0) {
            showMessage("The selected ZIP file is empty.", "error");
            return;
        }

        if (file.size > MAX_FILE_SIZE) {
            showMessage("Maximum upload size is 20 MB.", "error");
            return;
        }

        selectedFile = file;

        if (elements.fileName) {
            elements.fileName.textContent = file.name;
        }

        if (elements.fileSize) {
            elements.fileSize.textContent = formatSize(file.size);
        }

        if (elements.fileInfo) {
            elements.fileInfo.hidden = false;
        }

        if (elements.uploadBtn) {
            elements.uploadBtn.disabled = false;
        }

        if (elements.uploadStatus) {
            elements.uploadStatus.textContent =
                "Your archive is ready to import.";
        }

        setWorkflowState(elements.importState, "Ready", "running");
    }

    function removeSelectedFile() {
        selectedFile = null;

        if (elements.projectFile) {
            elements.projectFile.value = "";
        }

        if (elements.fileInfo) {
            elements.fileInfo.hidden = true;
        }

        if (elements.uploadBtn) {
            elements.uploadBtn.disabled = true;
        }

        if (elements.uploadStatus) {
            elements.uploadStatus.textContent =
                "Select a ZIP archive to continue";
        }

        setWorkflowState(elements.importState, "Waiting");
    }

    // ==========================================
    // UPLOAD PROJECT
    // ==========================================

    async function uploadProject() {
        if (!selectedFile) {
            showMessage("Please select a ZIP archive first.", "error");
            return;
        }

        clearMessage();

        setButtonLoading(elements.uploadBtn, true, "Importing project...");

        setWorkflowState(elements.importState, "Importing", "running");

        if (elements.uploadStatus) {
            elements.uploadStatus.textContent =
                "Validating and importing your project...";
        }

        try {
            const formData = new FormData();

            formData.append("file", selectedFile);

            const data = await apiRequest("/upload", {
                method: "POST",
                body: formData
            });

            uploadId = data.upload_id;

            if (!uploadId) {
                throw new Error(
                    "Upload ID was not returned by the server."
                );
            }

            resetProjectResults();

            if (elements.loadedProject) {
                elements.loadedProject.hidden = false;
            }

            if (elements.loadedProjectName) {
                elements.loadedProjectName.textContent =
                    data.filename || selectedFile.name;
            }

            if (elements.loadedProjectId) {
                elements.loadedProjectId.textContent =
                    `Project ID: ${uploadId}`;
            }

            enableProjectActions(true);

            setWorkflowState(
                elements.importState,
                "Imported",
                "completed"
            );

            if (elements.uploadStatus) {
                elements.uploadStatus.textContent =
                    "Project successfully imported.";
            }

            showMessage(
                "Project imported successfully. You can now analyse your code.",
                "success"
            );

        } catch (error) {
            console.error("Upload error:", error);

            setWorkflowState(elements.importState, "Failed", "error");

            showMessage(error.message, "error");

            if (elements.uploadStatus) {
                elements.uploadStatus.textContent =
                    "Import failed. Please try again.";
            }

        } finally {
            if (elements.uploadBtn) {
                setButtonLoading(elements.uploadBtn, false);
                elements.uploadBtn.disabled = !selectedFile;
            }
        }
    }

    // ==========================================
    // ANALYSIS DATA HELPERS
    // ==========================================

    function getAnalysisObject(data) {
        return (
            data?.analysis ||
            data?.analysis_result ||
            data?.results ||
            data ||
            {}
        );
    }

    function getIssues(data) {
        const analysis = getAnalysisObject(data);

        return firstArray(
            analysis.code_issues,
            analysis.issues,
            analysis.findings
        );
    }

    function getIssueSeverity(issue) {
        const value = String(
            issue?.severity ||
            issue?.type ||
            issue?.level ||
            "info"
        ).toLowerCase();

        if (value.includes("error") || value.includes("critical")) {
            return "error";
        }

        if (value.includes("warning")) {
            return "warning";
        }

        return "info";
    }

    function getIssueDescription(issue) {
        return (
            issue?.message ||
            issue?.description ||
            issue?.issue ||
            issue?.explanation ||
            "No additional details available."
        );
    }

    // ==========================================
    // ANALYSIS RENDERING
    // ==========================================

    function renderIssues() {
        if (!elements.issueList) return;

        const filtered = currentIssues.filter(issue => {
            return (
                activeFilter === "all" ||
                getIssueSeverity(issue) === activeFilter
            );
        });

        if (!filtered.length) {
            setEmptyState(
                elements.issueList,
                currentIssues.length
                    ? "No issues found in this category."
                    : "No code issues were detected."
            );

            return;
        }

        elements.issueList.innerHTML = filtered.map(issue => {
            const severity = getIssueSeverity(issue);

            const file =
                issue?.file ||
                issue?.filename ||
                "Unknown file";

            const line = issue?.line
                ? `Line ${issue.line}`
                : "";

            return `
                <article class="issue-item">
                    <div style="
                        display:flex;
                        align-items:center;
                        justify-content:space-between;
                        gap:12px;
                    ">
                        <strong>
                            ${escapeHTML(
                                issue?.title ||
                                issue?.rule ||
                                severity.toUpperCase()
                            )}
                        </strong>

                        <span style="
                            color:${
                                severity === "error"
                                    ? "var(--red)"
                                    : severity === "warning"
                                        ? "var(--yellow)"
                                        : "var(--accent)"
                            };
                            font-size:10px;
                            text-transform:uppercase;
                        ">
                            ${escapeHTML(severity)}
                        </span>
                    </div>

                    <p>${escapeHTML(getIssueDescription(issue))}</p>

                    <p style="color:var(--subtle);">
                        ${escapeHTML(file)}
                        ${line ? " · " + escapeHTML(line) : ""}
                    </p>
                </article>
            `;
        }).join("");
    }

    function getPythonFileCount(data) {
        const analysis = getAnalysisObject(data);

        const files =
            analysis.python_files ||
            analysis.files ||
            analysis.analyzed_files;

        if (Array.isArray(files)) {
            return files.length;
        }

        return (
            analysis.total_python_files ??
            analysis.python_file_count ??
            analysis.total_files ??
            0
        );
    }

    // ==========================================
    // RUN ANALYSIS
    // ==========================================

    async function runAnalysis() {
        if (!uploadId) return;

        clearMessage();

        setButtonLoading(elements.analyzeBtn, true, "Analysing...");

        setWorkflowState(elements.analysisState, "Running", "running");

        try {
            const data = await apiRequest(`/analyze/${uploadId}`);

            analysisData = data;
            currentIssues = getIssues(data);

            if (elements.downloadReportBtn) {
                elements.downloadReportBtn.disabled = false;
            }

            if (elements.copyAnalysisBtn) {
                elements.copyAnalysisBtn.disabled = false;
            }

            const fileCount = getPythonFileCount(data);

            if (elements.pythonFileCount) {
                elements.pythonFileCount.textContent = fileCount;
            }

            if (elements.issueCount) {
                elements.issueCount.textContent = currentIssues.length;
            }

            if (elements.overviewState) {
                elements.overviewState.textContent =
                    currentIssues.length ? "Review needed" : "Clean";
            }

            if (elements.issueSummary) {
                elements.issueSummary.textContent =
                    `${currentIssues.length} finding(s)`;
            }

            activeFilter = "all";

            document.querySelectorAll(".filter-button").forEach(button => {
                button.classList.toggle(
                    "active",
                    button.dataset.filter === "all"
                );
            });

            renderIssues();

            if (elements.analysisOutput) {
                elements.analysisOutput.hidden = false;
            }

            setWorkflowState(
                elements.analysisState,
                "Completed",
                "completed"
            );

            try {
                diagnosisData = await apiRequest(
                    `/diagnose/${uploadId}`
                );

                renderDiagnosis(diagnosisData);

            } catch (diagnosisError) {
                console.warn("Diagnosis endpoint:", diagnosisError);
            }

            showMessage("Source code analysis completed.", "success");

        } catch (error) {
            console.error("Analysis error:", error);

            setWorkflowState(elements.analysisState, "Failed", "error");

            showMessage(error.message, "error");

        } finally {
            setButtonLoading(elements.analyzeBtn, false);
            if (elements.analyzeBtn) {
                elements.analyzeBtn.disabled = !uploadId;
            }
        }
    }

    // ==========================================
    // DIAGNOSIS
    // ==========================================

    function renderDiagnosis(data) {
        const diagnosis =
            data?.diagnosis ||
            data?.diagnoses ||
            data;

        if (!elements.analysisOutput) return;

        const diagnoses = Array.isArray(diagnosis)
            ? diagnosis
            : firstArray(
                diagnosis?.diagnoses,
                diagnosis?.issues,
                diagnosis?.findings
            );

        if (!diagnoses.length) return;

        const existing = elements.analysisOutput.querySelector(
            ".diagnosis-section"
        );

        if (existing) existing.remove();

        const section = document.createElement("div");

        section.className = "result-body diagnosis-section";

        section.innerHTML = `
            <div class="subheading">
                <h4>Code diagnosis</h4>
                <span>${diagnoses.length} insight(s)</span>
            </div>

            <div class="issue-list" style="margin-top:13px;">
                ${diagnoses.map(item => `
                    <article class="issue-item">
                        <strong>
                            ${escapeHTML(
                                item?.title ||
                                item?.function ||
                                item?.issue ||
                                "Diagnosis"
                            )}
                        </strong>

                        <p>
                            ${escapeHTML(
                                item?.explanation ||
                                item?.description ||
                                item?.message ||
                                item?.issue ||
                                ""
                            )}
                        </p>
                    </article>
                `).join("")}
            </div>
        `;

        elements.analysisOutput.appendChild(section);
    }

    // ==========================================
    // ANALYSIS FILTERS
    // ==========================================

    document.querySelectorAll(".filter-button").forEach(button => {
        button.addEventListener("click", () => {
            activeFilter = button.dataset.filter || "all";

            document.querySelectorAll(".filter-button").forEach(item => {
                item.classList.toggle("active", item === button);
            });

            renderIssues();
        });
    });

    // ==========================================
    // TEST RESULT HELPERS
    // ==========================================

    function getTestExecution(data) {
        return (
            data?.test_execution ||
            data?.execution ||
            data?.test_result ||
            data?.results?.test_execution ||
            data?.results?.execution ||
            data ||
            {}
        );
    }

    function getExecutionText(execution) {
        return [
            execution?.output,
            execution?.stdout,
            execution?.stderr,
            execution?.log,
            execution?.message,
            execution?.error
        ]
            .filter(value =>
                value !== undefined &&
                value !== null &&
                value !== ""
            )
            .map(value =>
                typeof value === "string"
                    ? value
                    : JSON.stringify(value, null, 2)
            )
            .join("\n");
    }

    // ==========================================
    // ACCURATE PYTEST COUNTS
    // ==========================================

    function getTestCounts(data) {
        const execution = getTestExecution(data);
        const output = getExecutionText(execution);

        const lines = output.split(/\r?\n/);

        const summaryLines = lines.filter(line =>
            /\b\d+\s+(?:passed|failed|skipped|errors?|xfailed|xpassed)\b/i.test(line)
        );

        const summary = summaryLines.length
            ? summaryLines[summaryLines.length - 1]
            : "";

        function extractCount(pattern) {
            const match = summary.match(pattern);
            return match ? Number(match[1]) : 0;
        }

        const passed = extractCount(/(\d+)\s+passed\b/i);
        const failed = extractCount(/(\d+)\s+failed\b/i);
        const skipped = extractCount(/(\d+)\s+skipped\b/i);
        const errors = extractCount(/(\d+)\s+errors?\b/i);
        const xfailed = extractCount(/(\d+)\s+xfailed\b/i);
        const xpassed = extractCount(/(\d+)\s+xpassed\b/i);

        const total =
            passed + failed + skipped + errors + xfailed + xpassed;

        return {
            passed,
            failed,
            skipped,
            errors,
            xfailed,
            xpassed,
            total,
            output
        };
    }

    // ==========================================
    // TEST FILE DETAILS
    // ==========================================

    function formatTestDetail(detail) {
        if (
            typeof detail === "string" ||
            typeof detail === "number"
        ) {
            return String(detail);
        }

        if (!detail || typeof detail !== "object") {
            return "";
        }

        const name =
            detail.name ||
            detail.function ||
            detail.test_name ||
            detail.id ||
            "Test";

        const line = detail.line
            ? ` (Line ${detail.line})`
            : "";

        const status = detail.status
            ? ` — ${detail.status}`
            : "";

        return `${name}${line}${status}`;
    }

    function renderTestFiles(data) {
        if (!elements.testFiles) return;

        const files = safeArray(data?.test_files);

        const inspection = firstArray(
            data?.test_inspection,
            data?.inspection,
            data?.test_details
        );

        const execution = getTestExecution(data);
        const output = getExecutionText(execution);

        let html = "";

        if (files.length) {
            html += files.map(file => {
                const name = typeof file === "string"
                    ? file
                    : file?.file ||
                      file?.path ||
                      file?.name ||
                      "Test file";

                return `
                    <article class="test-file-item">
                        <strong>${escapeHTML(name)}</strong>
                        <p>Test file discovered in the project.</p>
                    </article>
                `;
            }).join("");
        }

        if (inspection.length) {
            html += inspection.map(item => {
                const name =
                    item?.file ||
                    item?.filename ||
                    item?.path ||
                    "Test inspection";

                const details =
                    item?.functions ||
                    item?.test_functions ||
                    item?.tests ||
                    [];

                const detailText = Array.isArray(details)
                    ? details.map(formatTestDetail)
                        .filter(Boolean)
                        .join(", ")
                    : formatTestDetail(details);

                return `
                    <article class="test-file-item">
                        <strong>${escapeHTML(name)}</strong>

                        <p>
                            ${escapeHTML(
                                detailText ||
                                "No test function details available."
                            )}
                        </p>

                        ${
                            item?.total_tests !== undefined
                                ? `<p>${escapeHTML(item.total_tests)} test function(s) detected</p>`
                                : ""
                        }

                        ${
                            item?.error
                                ? `<p class="test-error">${escapeHTML(item.error)}</p>`
                                : ""
                        }
                    </article>
                `;
            }).join("");
        }

        if (output) {
            html += `
                <article class="test-file-item">
                    <strong>Execution details</strong>
                    <pre class="raw-output">${escapeHTML(output)}</pre>
                </article>
            `;
        }

        if (!html) {
            html = `
                <div class="empty-state">
                    No test files or execution details were returned.
                </div>
            `;
        }

        elements.testFiles.innerHTML = html;
    }

    // ==========================================
    // REPAIR SUGGESTION DATA
    // ==========================================

    function getRepairSuggestions(data) {
        const candidates = [
            data?.repair_suggestions,
            data?.suggestions,
            data?.repair?.suggestions,
            data?.diagnosis?.repair_suggestions,
            data?.results?.repair_suggestions,
            data?.failure_diagnosis?.suggestions,
            data?.repair_result?.suggestions
        ];

        for (const candidate of candidates) {
            if (Array.isArray(candidate)) {
                return candidate;
            }

            if (Array.isArray(candidate?.suggestions)) {
                return candidate.suggestions;
            }
        }

        return [];
    }

    // ==========================================
    // REMOTE TEST STATUS POLLING
    // ==========================================

    async function waitForRemoteTests() {
        for (
            let attempt = 0;
            attempt < MAX_POLL_ATTEMPTS;
            attempt++
        ) {
            await delay(POLL_INTERVAL);

            const data = await apiRequest(
                `/test-status/${uploadId}`
            );

            if (data.status !== "running") {
                return data;
            }

            if (elements.testSummary) {
                elements.testSummary.textContent =
                    `Remote test execution in progress... (${attempt + 1}/${MAX_POLL_ATTEMPTS})`;
            }
        }

        throw new Error(
            "Remote execution timed out while waiting for results. Check the GitHub Actions workflow."
        );
    }

    // ==========================================
    // RUN TESTS - REMOTE GITHUB ACTIONS
    // ==========================================

    async function runTests() {
        if (!uploadId) return;

        clearMessage();

        setButtonLoading(
            elements.testBtn,
            true,
            "Starting remote tests..."
        );

        setWorkflowState(
            elements.testState,
            "Starting",
            "running"
        );

        if (elements.testSummary) {
            elements.testSummary.textContent =
                "Submitting project to the remote test runner...";
        }

        try {
            let data = await apiRequest(`/test/${uploadId}`);

            if (data.status === "running") {
                setWorkflowState(
                    elements.testState,
                    "Running remotely",
                    "running"
                );

                if (elements.testSummary) {
                    elements.testSummary.textContent =
                        "GitHub Actions runner is preparing your project...";
                }

                data = await waitForRemoteTests();
            }

            testData = data;

            if (elements.copyTestBtn) {
                elements.copyTestBtn.disabled = false;
            }

            const execution = getTestExecution(data);
            const counts = getTestCounts(data);

            if (elements.totalTestCount) {
                elements.totalTestCount.textContent = counts.total;
            }

            if (elements.testPassedInline) {
                elements.testPassedInline.textContent = counts.passed;
            }

            if (elements.testFailedInline) {
                elements.testFailedInline.textContent = counts.failed;
            }

            if (elements.testSkippedInline) {
                elements.testSkippedInline.textContent = counts.skipped;
            }

            const status = String(
                data.status || execution.status || ""
            ).toLowerCase();

            if (elements.testSummary) {
                if (status === "passed") {
                    elements.testSummary.textContent =
                        "All discovered tests passed.";

                } else if (status === "failed") {
                    elements.testSummary.textContent =
                        "Test failures detected. Review the diagnosis and repair suggestions.";

                } else if (status === "no_tests_found") {
                    elements.testSummary.textContent =
                        "No pytest tests were collected.";

                } else {
                    elements.testSummary.textContent =
                        data.message ||
                        execution.message ||
                        "Test execution could not be completed.";
                }
            }

            renderTestFiles(data);

            if (elements.testOutput) {
                elements.testOutput.hidden = false;
            }

            if (status === "passed") {
                setWorkflowState(
                    elements.testState,
                    "Passed",
                    "completed"
                );

            } else if (status === "failed") {
                setWorkflowState(
                    elements.testState,
                    "Failures found",
                    "warning"
                );

            } else if (status === "no_tests_found") {
                setWorkflowState(
                    elements.testState,
                    "No tests",
                    "warning"
                );

            } else {
                setWorkflowState(
                    elements.testState,
                    "Execution error",
                    "error"
                );
            }

            repairData = getRepairSuggestions(data);
            currentSuggestions = repairData;

            renderRepairSuggestions();

            if (status === "passed") {
                showMessage(
                    "Remote test execution completed. All tests passed.",
                    "success"
                );

            } else if (status === "failed") {
                showMessage(
                    "Remote tests completed with failures. Review repair suggestions.",
                    "error"
                );

            } else if (status === "no_tests_found") {
                showMessage(
                    "No pytest tests were found in the uploaded project.",
                    "info"
                );

            } else {
                showMessage(
                    data.message || "Remote test execution failed.",
                    "error"
                );
            }

        } catch (error) {
            console.error("Remote test execution error:", error);

            setWorkflowState(
                elements.testState,
                "Failed",
                "error"
            );

            if (elements.testSummary) {
                elements.testSummary.textContent = error.message;
            }

            setEmptyState(
                elements.testFiles,
                `Remote test execution failed: ${error.message}`
            );

            if (elements.testOutput) {
                elements.testOutput.hidden = false;
            }

            showMessage(error.message, "error");

        } finally {
            setButtonLoading(elements.testBtn, false);

            if (elements.testBtn) {
                elements.testBtn.disabled = !uploadId;
            }
        }
    }

    // ==========================================
    // RENDER REPAIR SUGGESTIONS
    // ==========================================

    function renderRepairSuggestions() {
        if (!elements.repairOutput) return;

        if (!currentSuggestions.length) {
            setEmptyState(
                elements.repairOutput,
                "No automatic repair suggestions were returned by the backend. Check test execution and diagnosis results."
            );

            setWorkflowState(elements.repairState, "No suggestions");

            if (elements.repairStatus) {
                elements.repairStatus.textContent = "No suggestions";
            }

            return;
        }

        setWorkflowState(
            elements.repairState,
            `${currentSuggestions.length} suggestion(s)`,
            "warning"
        );

        if (elements.repairStatus) {
            elements.repairStatus.textContent = "Pending review";
        }

        elements.repairOutput.innerHTML =
            currentSuggestions.map((suggestion, index) => {

                const file =
                    suggestion?.file ||
                    suggestion?.filename ||
                    suggestion?.path ||
                    "Unknown file";

                const functionName =
                    suggestion?.function ||
                    suggestion?.function_name ||
                    suggestion?.test_name ||
                    "Code issue";

                const issue =
                    suggestion?.issue ||
                    suggestion?.explanation ||
                    suggestion?.message ||
                    suggestion?.description ||
                    "A potential code issue was identified.";

                const explanation =
                    suggestion?.explanation ||
                    suggestion?.reason ||
                    "Review the proposed replacement before applying it.";

                const status = suggestion?.status || "pending";

                return `
                    <article
                        class="repair-suggestion"
                        data-suggestion-index="${index}"
                        style="
                            margin-bottom:12px;
                            padding:16px;
                            border:1px solid var(--border);
                            border-radius:7px;
                            background:#111923;
                        "
                    >
                        <div style="
                            display:flex;
                            justify-content:space-between;
                            align-items:center;
                            gap:12px;
                            flex-wrap:wrap;
                        ">
                            <span style="
                                color:var(--accent);
                                font-family:'JetBrains Mono',monospace;
                                font-size:9px;
                                letter-spacing:.8px;
                            ">
                                REPAIR SUGGESTION ${index + 1}
                            </span>

                            <span style="
                                color:${
                                    status === "applied"
                                        ? "var(--green)"
                                        : "var(--yellow)"
                                };
                                font-size:10px;
                                text-transform:uppercase;
                            ">
                                ${escapeHTML(status)}
                            </span>
                        </div>

                        <h4 style="
                            margin-top:13px;
                            font-size:13px;
                            color:var(--text);
                        ">
                            ${escapeHTML(functionName)}
                        </h4>

                        <p style="
                            margin-top:7px;
                            color:var(--muted);
                            font-size:11px;
                            line-height:1.7;
                        ">
                            ${escapeHTML(issue)}
                        </p>

                        <div style="
                            margin-top:13px;
                            padding:11px;
                            border:1px solid var(--border-soft);
                            border-radius:5px;
                            background:#0c1219;
                        ">
                            <div style="
                                color:var(--subtle);
                                font-size:9px;
                                letter-spacing:.6px;
                                font-family:'JetBrains Mono',monospace;
                            ">
                                PROPOSED CHANGE
                            </div>

                            <p style="
                                margin-top:7px;
                                color:#b7c7da;
                                font-size:11px;
                                line-height:1.7;
                            ">
                                ${escapeHTML(explanation)}
                            </p>
                        </div>

                        <div style="
                            display:flex;
                            align-items:center;
                            justify-content:space-between;
                            gap:10px;
                            flex-wrap:wrap;
                            margin-top:14px;
                        ">
                            <span style="
                                color:var(--subtle);
                                font-size:10px;
                                overflow-wrap:anywhere;
                            ">
                                ${escapeHTML(file)}
                            </span>

                            <button
                                type="button"
                                class="secondary-button review-suggestion-btn"
                                data-index="${index}"
                            >
                                Review this change
                            </button>
                        </div>
                    </article>
                `;
            }).join("");
    }

    // ==========================================
    // LOAD SUGGESTION INTO PATCH EDITOR
    // ==========================================

    function loadSuggestion(index) {
        const suggestion = currentSuggestions[index];

        if (!suggestion) return;

        activeSuggestion = suggestion;

        if (elements.repairFile) {
            elements.repairFile.value =
                suggestion.file ||
                suggestion.filename ||
                suggestion.path ||
                "";
        }

        if (elements.originalCode) {
            elements.originalCode.value =
                suggestion.original_code ||
                suggestion.original ||
                suggestion.old_code ||
                "";
        }

        if (elements.replacementCode) {
            elements.replacementCode.value =
                suggestion.replacement ||
                suggestion.replacement_code ||
                suggestion.new_code ||
                "";
        }

        if (elements.diffView) {
            elements.diffView.hidden = true;
            elements.diffView.innerHTML = "";
        }

        // Enable Apply only when all required patch fields exist.
        const canApply = Boolean(
            elements.repairFile?.value.trim() &&
            elements.originalCode?.value.trim() &&
            elements.replacementCode?.value.trim()
        );

        if (elements.applyFixBtn) {
            elements.applyFixBtn.disabled = !canApply;
        }

        setFeedback(
            `Reviewing suggested change for ${
                suggestion.function ||
                suggestion.file ||
                "selected code"
            }.`,
            "info"
        );

        const review = $("patchReview");

        if (review) {
            review.scrollIntoView({
                behavior: "smooth",
                block: "start"
            });
        }

        elements.repairFile?.focus({
            preventScroll: true
        });
    }

    // ==========================================
    // COMPARE PATCH
    // ==========================================

    function comparePatch() {
        const original = elements.originalCode?.value || "";
        const replacement = elements.replacementCode?.value || "";

        if (!original.trim() || !replacement.trim()) {
            setFeedback(
                "Enter both original and replacement code before comparing.",
                "error"
            );

            return;
        }

        if (!elements.diffView) return;

        elements.diffView.innerHTML = `
            <div class="diff-section diff-removed">
                <div class="diff-label">ORIGINAL CODE</div>
                <pre>${escapeHTML(original)}</pre>
            </div>

            <div class="diff-section diff-added">
                <div class="diff-label">REPLACEMENT CODE</div>
                <pre>${escapeHTML(replacement)}</pre>
            </div>
        `;

        elements.diffView.hidden = false;

        setFeedback(
            "Code comparison is ready. Review both versions before applying.",
            "success"
        );
    }

    // ==========================================
    // CLEAR PATCH EDITOR
    // ==========================================

    function clearPatchEditor() {
        activeSuggestion = null;

        if (elements.repairFile) {
            elements.repairFile.value = "";
        }

        if (elements.originalCode) {
            elements.originalCode.value = "";
        }

        if (elements.replacementCode) {
            elements.replacementCode.value = "";
        }

        if (elements.diffView) {
            elements.diffView.hidden = true;
            elements.diffView.innerHTML = "";
        }

        if (elements.applyFixBtn) {
            elements.applyFixBtn.disabled = true;
        }

        setFeedback("");
    }

    // ==========================================
    // APPLY APPROVED PATCH
    // ==========================================

    async function applyPatch() {
        if (!uploadId) {
            setFeedback("Import a project first.", "error");
            return;
        }

        const file = elements.repairFile?.value.trim() || "";
        const original = elements.originalCode?.value || "";
        const replacement = elements.replacementCode?.value || "";

        if (!file || !original.trim() || !replacement.trim()) {
            setFeedback(
                "File path, original code and replacement code are required.",
                "error"
            );

            return;
        }

        if (original === replacement) {
            setFeedback(
                "Original and replacement code are identical.",
                "error"
            );

            return;
        }

        const approved = window.confirm(
            `Apply this code change to ${file}?\n\n` +
            "A backup should be created by the backend before modifying the file."
        );

        if (!approved) return;

        setButtonLoading(elements.applyFixBtn, true, "Applying...");

        setFeedback("Applying approved code changes...", "info");

        try {
            const data = await apiRequest(
                `/apply-fix/${uploadId}`,
                {
                    method: "POST",

                    headers: {
                        "Content-Type": "application/json"
                    },

                    body: JSON.stringify({
                        file,
                        original_code: original,
                        replacement,
                        approved: true
                    })
                }
            );

            setWorkflowState(
                elements.repairState,
                "Applied",
                "completed"
            );

            if (elements.repairStatus) {
                elements.repairStatus.textContent = "Applied";
            }

            setFeedback(
                data.message || "Patch applied successfully.",
                "success"
            );

            showMessage(
                "Approved code changes were applied successfully.",
                "success"
            );

            if (activeSuggestion) {
                activeSuggestion.status = "applied";
            }

            renderRepairSuggestions();

            if (elements.applyFixBtn) {
                elements.applyFixBtn.disabled = true;
            }

        } catch (error) {
            console.error("Patch application error:", error);

            setFeedback(error.message, "error");

            showMessage(
                `Unable to apply patch: ${error.message}`,
                "error"
            );

        } finally {
            if (elements.applyFixBtn) {
                setButtonLoading(elements.applyFixBtn, false);

                // Do not enable again after a successful patch.
                const alreadyApplied =
                    activeSuggestion?.status === "applied";

                const canApply =
                    Boolean(
                        elements.repairFile?.value.trim() &&
                        elements.originalCode?.value.trim() &&
                        elements.replacementCode?.value.trim()
                    );

                elements.applyFixBtn.disabled =
                    alreadyApplied || !canApply;
            }
        }
    }

    // ==========================================
    // COPY REPORTS
    // ==========================================

    async function copyText(text, label) {
        try {
            await navigator.clipboard.writeText(text);

            showMessage(`${label} copied to clipboard.`, "success");

        } catch (error) {
            console.error("Clipboard error:", error);

            showMessage(
                "Could not copy. Please check browser permissions.",
                "error"
            );
        }
    }

    function buildAnalysisReport() {
        const lines = [
            "FIXLOOP AI - ANALYSIS REPORT",
            "================================",
            `Project ID: ${uploadId || "N/A"}`,
            `Python files: ${getPythonFileCount(analysisData || {})}`,
            `Issues found: ${currentIssues.length}`,
            "",
            "DETECTED ISSUES",
            "================================"
        ];

        currentIssues.forEach((issue, index) => {
            lines.push(
                `${index + 1}. ${issue.title || issue.rule || "Issue"}`,
                `Severity: ${getIssueSeverity(issue)}`,
                `File: ${issue.file || issue.filename || "Unknown"}`,
                `Description: ${getIssueDescription(issue)}`,
                ""
            );
        });

        return lines.join("\n");
    }

    function buildTestReport() {
        if (!testData) return "No test report available.";

        const counts = getTestCounts(testData);

        return [
            "FIXLOOP AI - TEST EXECUTION REPORT",
            "================================",
            `Project ID: ${uploadId}`,
            `Status: ${testData.status || "Unknown"}`,
            `Total tests: ${counts.total}`,
            `Passed: ${counts.passed}`,
            `Failed: ${counts.failed}`,
            `Skipped: ${counts.skipped}`,
            `Errors: ${counts.errors}`,
            "",
            "EXECUTION OUTPUT",
            "================================",
            counts.output || "No output"
        ].join("\n");
    }

    // ==========================================
    // DOWNLOAD REPORT
    // ==========================================

    function downloadReport() {
        if (!analysisData) {
            showMessage(
                "Run analysis before downloading a report.",
                "error"
            );

            return;
        }

        try {
            const report = buildAnalysisReport();

            const blob = new Blob(
                [report],
                { type: "text/plain;charset=utf-8" }
            );

            const url = URL.createObjectURL(blob);
            const link = document.createElement("a");

            link.href = url;
            link.download = "FixLoop-Analysis-Report.txt";

            document.body.appendChild(link);
            link.click();
            link.remove();

            setTimeout(() => {
                URL.revokeObjectURL(url);
            }, 1000);

            showMessage(
                "Analysis report download started.",
                "success"
            );

        } catch (error) {
            console.error("Download error:", error);

            showMessage(
                `Download failed: ${error.message}`,
                "error"
            );
        }
    }

    // ==========================================
    // EVENT LISTENERS
    // ==========================================

    elements.browseBtn?.addEventListener("click", () => {
        elements.projectFile?.click();
    });

    elements.projectFile?.addEventListener("change", event => {
        selectFile(event.target.files?.[0]);
    });

    elements.removeFileBtn?.addEventListener(
        "click",
        removeSelectedFile
    );

    elements.uploadBtn?.addEventListener("click", uploadProject);
    elements.analyzeBtn?.addEventListener("click", runAnalysis);
    elements.testBtn?.addEventListener("click", runTests);
    elements.compareBtn?.addEventListener("click", comparePatch);
    elements.clearPatchBtn?.addEventListener("click", clearPatchEditor);
    elements.applyFixBtn?.addEventListener("click", applyPatch);

    elements.copyAnalysisBtn?.addEventListener("click", () => {
        if (!analysisData) {
            showMessage("No analysis report available.", "error");
            return;
        }

        copyText(buildAnalysisReport(), "Analysis report");
    });

    elements.copyTestBtn?.addEventListener("click", () => {
        if (!testData) {
            showMessage("No test report available.", "error");
            return;
        }

        copyText(buildTestReport(), "Test report");
    });

    elements.downloadReportBtn?.addEventListener(
        "click",
        downloadReport
    );

    // ==========================================
    // REPAIR SUGGESTION CLICK HANDLER
    // ==========================================

    elements.repairOutput?.addEventListener("click", event => {
        const button = event.target.closest(
            ".review-suggestion-btn"
        );

        if (!button) return;

        const index = Number(button.dataset.index);

        loadSuggestion(index);
    });

    // ==========================================
    // DRAG AND DROP
    // ==========================================

    elements.dropZone?.addEventListener("dragover", event => {
        event.preventDefault();

        elements.dropZone.classList.add("drag-over");
    });

    elements.dropZone?.addEventListener("dragleave", event => {
        if (!elements.dropZone.contains(event.relatedTarget)) {
            elements.dropZone.classList.remove("drag-over");
        }
    });

    elements.dropZone?.addEventListener("drop", event => {
        event.preventDefault();

        elements.dropZone.classList.remove("drag-over");

        const file = event.dataTransfer?.files?.[0];

        if (file) {
            selectFile(file);
        }
    });

    // ==========================================
    // INITIALISE
    // ==========================================

    enableProjectActions(false);

    if (elements.uploadBtn) {
        elements.uploadBtn.disabled = true;
    }

    if (elements.loadedProject) {
        elements.loadedProject.hidden = true;
    }

    if (elements.fileInfo) {
        elements.fileInfo.hidden = true;
    }

    if (elements.analysisOutput) {
        elements.analysisOutput.hidden = true;
    }

    if (elements.testOutput) {
        elements.testOutput.hidden = true;
    }

    if (elements.downloadReportBtn) {
        elements.downloadReportBtn.disabled = true;
    }

    if (elements.copyAnalysisBtn) {
        elements.copyAnalysisBtn.disabled = true;
    }

    if (elements.copyTestBtn) {
        elements.copyTestBtn.disabled = true;
    }

    if (elements.applyFixBtn) {
        elements.applyFixBtn.disabled = true;
    }

    checkBackend();

});
