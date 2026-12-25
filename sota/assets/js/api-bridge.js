(function () {
    "use strict";

    function apiBase() {
        return String(window.SOTA_API_BASE_URL || "").replace(/\/$/, "");
    }

    function formatApiErrorDetail(detail, status) {
        if (typeof detail === "string" && detail.trim()) return detail;
        if (Array.isArray(detail)) {
            var messages = detail.map(function (item) {
                if (!item || typeof item !== "object") return "";
                var msg = typeof item.msg === "string" ? item.msg : "";
                var loc = Array.isArray(item.loc) ? item.loc.slice(1).join(".") : "";
                return loc && msg ? (loc + ": " + msg) : msg;
            }).filter(Boolean);
            if (messages.length) return messages.join("; ");
        }
        return "FastAPI trả HTTP " + status;
    }

    async function apiRequest(path, options) {
        options = options || {};
        options.credentials = "include";
        options.headers = Object.assign({ Accept: "application/json" }, options.headers || {});
        var response = await fetch(apiBase() + path, options);
        var result = {};
        try { result = await response.json(); } catch (_) {}
        if (!response.ok) throw new Error(formatApiErrorDetail(result.detail, response.status));
        return result;
    }

    function legacyAiRequest(url, input) {
        var data = input || {};
        if (typeof data === "string") data = Object.fromEntries(new URLSearchParams(data));
        var operation = "description";
        var path = String(url || "");
        if (/ajax_ai_dany\.php(?:\?|$)/i.test(path)) operation = "outline";
        else if (/ajax_ai2\.php(?:\?|$)/i.test(path)) operation = "article_from_outline";
        else if (/ajax_ai_tieude\.php(?:\?|$)/i.test(path)) operation = "title";
        else if (/ajax_ai_anh\.php(?:\?|$)/i.test(path)) operation = "image_prompt";
        else if (/ajax_ai_product\.php(?:\?|$)/i.test(path)) operation = "product";
        else if (/ajax_ai_mota\.php(?:\?|$)/i.test(path)) operation = "description";

        var outline = [];
        if (operation === "article_from_outline" && data.dany) {
            try { outline = JSON.parse(data.dany); }
            catch (_) { throw new Error("Dàn ý AI không đúng định dạng JSON"); }
        }
        return apiRequest("/api/ai/generate", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                operation: operation,
                keyword: String(data.key || data.keyword || "").trim(),
                style: String(data.pc || data.style || "thân thiện, rõ ràng"),
                length: Math.max(50, Math.min(5000, Number(data.dd) || 800)),
                outline: outline,
                section: operation === "product" ? "mota" : "noidung"
            })
        }).then(function (result) {
            if (operation === "outline") {
                return JSON.stringify({ result: "```json\n" + JSON.stringify(result.outline || []) + "\n```" });
            }
            return result.text || "";
        });
    }

    if (window.jQuery && window.jQuery.ajax && !window.jQuery.ajax.__sotaFastApiBridge) {
        var originalAjax = window.jQuery.ajax;
        var bridgedAjax = function (first, second) {
            var options = typeof first === "string" ? Object.assign({}, second || {}, { url: first }) : Object.assign({}, first || {});
            if (!/ajax_ai(?:_dany|2|_mota|_tieude|_anh|_product)?\.php(?:\?|$)/i.test(String(options.url || ""))) {
                return originalAjax.apply(this, arguments);
            }
            var request = legacyAiRequest(options.url, options.data);
            request.then(function (value) {
                if (typeof options.success === "function") options.success(value, "success", null);
                if (typeof options.complete === "function") options.complete(null, "success");
            }).catch(function (error) {
                var xhr = { status: 502, responseJSON: { detail: error.message }, responseText: error.message };
                if (typeof options.error === "function") options.error(xhr, "error", error.message);
                else window.alert(error.message);
                if (typeof options.complete === "function") options.complete(xhr, "error");
            });
            return { abort: function () {} };
        };
        bridgedAjax.__sotaFastApiBridge = true;
        window.jQuery.ajax = bridgedAjax;
    }

    function setupAiSettings() {
        var page = new URL(window.location.href);
        if (page.searchParams.get("com") !== "setting" || page.searchParams.get("act") !== "capnhat") return;
        var content = document.querySelector("section.content");
        if (!content || document.getElementById("sota-ai-provider-settings")) return;
        var card = document.createElement("div");
        card.className = "card card-primary card-outline text-sm mt-3";
        card.id = "sota-ai-provider-settings";
        card.innerHTML = '<div class="card-header"><h3 class="card-title">Cấu hình AI</h3></div>' +
            '<div class="card-body"><p class="text-muted">Chọn nhà cung cấp, API key và mô hình. API key được mã hóa trên máy chủ và không hiển thị lại.</p>' +
            '<div class="row"><div class="form-group col-md-4"><label for="sota-ai-provider">Nhà cung cấp</label><select id="sota-ai-provider" class="form-control">' +
            '<option value="openai">OpenAI</option><option value="google">Google Gemini</option><option value="anthropic">Anthropic</option><option value="openai_compatible">API tương thích OpenAI</option></select></div>' +
            '<div class="form-group col-md-4"><label for="sota-ai-model">Mô hình</label><input id="sota-ai-model" class="form-control" list="sota-ai-model-list" maxlength="200" placeholder="Ví dụ: gpt-4o-mini"><datalist id="sota-ai-model-list"></datalist></div>' +
            '<div class="form-group col-md-4"><label for="sota-ai-key">API key</label><input id="sota-ai-key" type="password" class="form-control" autocomplete="new-password" placeholder="Để trống nếu giữ key hiện tại"></div>' +
            '<div class="form-group col-md-8" id="sota-ai-base-wrap"><label for="sota-ai-base">Địa chỉ API tương thích OpenAI</label><input id="sota-ai-base" class="form-control" type="url" placeholder="https://api.example.com/v1"></div>' +
            '<div class="form-group col-md-4 d-flex align-items-end"><div class="custom-control custom-checkbox mb-2"><input type="checkbox" class="custom-control-input" id="sota-ai-clear-key"><label class="custom-control-label" for="sota-ai-clear-key">Xóa API key đã lưu</label></div></div></div>' +
            '<div class="d-flex flex-wrap align-items-center"><button type="button" class="btn btn-sm bg-gradient-primary mr-2" id="sota-ai-save">Lưu cấu hình</button>' +
            '<button type="button" class="btn btn-sm bg-gradient-info mr-2" id="sota-ai-models">Tải danh sách mô hình</button>' +
            '<button type="button" class="btn btn-sm bg-gradient-success mr-2" id="sota-ai-test">Lưu và thử AI</button><span id="sota-ai-status" role="status" class="ml-2"></span></div></div>';
        content.appendChild(card);
        var provider = card.querySelector("#sota-ai-provider");
        var model = card.querySelector("#sota-ai-model");
        var key = card.querySelector("#sota-ai-key");
        var base = card.querySelector("#sota-ai-base");
        var clearKey = card.querySelector("#sota-ai-clear-key");
        var status = card.querySelector("#sota-ai-status");
        var baseWrap = card.querySelector("#sota-ai-base-wrap");
        function setStatus(message, isError) {
            status.textContent = message;
            status.className = "ml-2 " + (isError ? "text-danger" : "text-success");
        }
        function updateProviderField() { baseWrap.style.display = provider.value === "openai_compatible" ? "" : "none"; }
        function settingsPayload() {
            return { provider: provider.value, model: model.value.trim(), base_url: base.value.trim(), api_key: key.value, clear_api_key: clearKey.checked };
        }
        async function saveSettings() {
            var result = await apiRequest("/api/admin/ai-settings", {
                method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify(settingsPayload())
            });
            key.value = "";
            clearKey.checked = false;
            setStatus("Đã lưu. API key: " + (result.api_key_hint || "chưa cấu hình"), false);
            return result;
        }
        provider.addEventListener("change", updateProviderField);
        card.querySelector("#sota-ai-save").addEventListener("click", function () {
            saveSettings().catch(function (error) { setStatus(error.message, true); });
        });
        card.querySelector("#sota-ai-models").addEventListener("click", async function () {
            try {
                await saveSettings();
                var result = await apiRequest("/api/ai/models");
                var list = card.querySelector("#sota-ai-model-list");
                list.replaceChildren();
                (result.models || []).forEach(function (name) {
                    var option = document.createElement("option"); option.value = name; list.appendChild(option);
                });
                setStatus((result.models || []).length + " mô hình có thể chọn. Gõ tên khác nếu provider không liệt kê mô hình.", false);
            } catch (error) { setStatus(error.message, true); }
        });
        card.querySelector("#sota-ai-test").addEventListener("click", async function () {
            try {
                await saveSettings();
                await apiRequest("/api/ai/generate", {
                    method: "POST", headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ operation: "title", keyword: "Kiểm tra kết nối AI", language: "vi" })
                });
                setStatus("Kết nối thành công với mô hình " + model.value.trim(), false);
            } catch (error) { setStatus(error.message, true); }
        });
        apiRequest("/api/admin/ai-settings").then(function (settings) {
            provider.value = settings.provider || "openai";
            model.value = settings.model || "";
            base.value = settings.base_url || "";
            updateProviderField();
            setStatus(settings.has_api_key ? "API key đã lưu " + settings.api_key_hint : "Chưa cấu hình API key", !settings.has_api_key);
        }).catch(function (error) { setStatus(error.message, true); });
    }

    function setupOneSignalSettings() {
        var page = new URL(window.location.href);
        if ((page.searchParams.get("com") || "").toLowerCase() !== "pushonesignal" || page.searchParams.get("act") !== "man") return;
        var content = document.querySelector("section.content");
        if (!content || document.getElementById("sota-onesignal-settings")) return;
        var card = document.createElement("div");
        card.className = "card card-primary card-outline text-sm mt-3";
        card.id = "sota-onesignal-settings";
        card.innerHTML = '<div class="card-header"><h3 class="card-title">Kết nối OneSignal</h3></div>' +
            '<div class="card-body"><p class="text-muted">App ID và REST API key được mã hóa trên máy chủ. API key không hiển thị lại.</p>' +
            '<div class="row"><div class="form-group col-md-6"><label for="sota-one-app-id">App ID</label><input id="sota-one-app-id" class="form-control" maxlength="64" placeholder="OneSignal App ID"></div>' +
            '<div class="form-group col-md-6"><label for="sota-one-key">REST API key</label><input id="sota-one-key" class="form-control" type="password" autocomplete="new-password" placeholder="Để trống nếu giữ key hiện tại"></div>' +
            '<div class="form-group col-12"><div class="custom-control custom-checkbox"><input type="checkbox" class="custom-control-input" id="sota-one-clear-key"><label class="custom-control-label" for="sota-one-clear-key">Xóa REST API key đã lưu</label></div></div></div>' +
            '<button type="button" class="btn btn-sm bg-gradient-primary" id="sota-one-save">Lưu kết nối</button><span class="ml-2" id="sota-one-status" role="status"></span></div>';
        content.appendChild(card);
        var appId = card.querySelector("#sota-one-app-id");
        var apiKey = card.querySelector("#sota-one-key");
        var clearKey = card.querySelector("#sota-one-clear-key");
        var status = card.querySelector("#sota-one-status");
        function show(message, error) {
            status.textContent = message;
            status.className = "ml-2 " + (error ? "text-danger" : "text-success");
        }
        apiRequest("/api/admin/onesignal-settings").then(function (result) {
            appId.value = result.app_id || "";
            show(result.has_rest_api_key ? "REST API key đã lưu " + result.api_key_hint : "Chưa cấu hình REST API key", !result.has_rest_api_key);
        }).catch(function (error) { show(error.message, true); });
        card.querySelector("#sota-one-save").addEventListener("click", async function () {
            try {
                var result = await apiRequest("/api/admin/onesignal-settings", {
                    method: "PUT", headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ app_id: appId.value.trim(), rest_api_key: apiKey.value, clear_rest_api_key: clearKey.checked })
                });
                apiKey.value = "";
                clearKey.checked = false;
                show(result.has_rest_api_key ? "Đã lưu key " + result.api_key_hint : "Chưa cấu hình REST API key", !result.has_rest_api_key);
            } catch (error) { show(error.message, true); }
        });
    }

    function putNamedValue(target, name, value) {
        var parts = name.replace(/\]/g, "").split("[");
        var current = target;
        parts.forEach(function (part, index) {
            if (!part) return;
            if (index === parts.length - 1) {
                current[part] = value;
                return;
            }
            if (!current[part] || typeof current[part] !== "object") current[part] = {};
            current = current[part];
        });
    }

    function apiFormPayload(form) {
        var payload = { data: {}, seo: {} };
        for (var pair of new FormData(form).entries()) {
            var name = pair[0];
            var value = pair[1];
            if (name === "id") continue;
            if (typeof File !== "undefined" && value instanceof File) {
                if (value.size > 0) throw new Error("Tệp đính kèm cần được tải lên trước khi lưu cấu hình");
                continue;
            }
            if (name.indexOf("data[") === 0) putNamedValue(payload.data, name.slice(5), String(value));
            else if (name.indexOf("dataSeo[") === 0) putNamedValue(payload.seo, name.slice(8), String(value));
        }
        return payload;
    }

    function showApiNotice(message, isError) {
        if (window.Swal && typeof window.Swal.fire === "function") {
            window.Swal.fire({ text: message, icon: isError ? "error" : "success", confirmButtonText: "Đóng" });
        } else {
            window.alert(message);
        }
    }

    function setupSiteSettings() {
        var page = new URL(window.location.href);
        if (page.searchParams.get("com") !== "setting" || page.searchParams.get("act") !== "capnhat") return;
        if (page.searchParams.get("saved") === "1") {
            showApiNotice("Đã lưu cấu hình website qua FastAPI.", false);
            page.searchParams.delete("saved");
            window.history.replaceState({}, "", page.pathname + (page.search ? page.search : "") + page.hash);
        }
        var form = document.querySelector('form.validation-form[action*="com=setting"][action*="act=save"]');
        if (!form || form.dataset.sotaApiBound) return;
        form.dataset.sotaApiBound = "1";
        form.addEventListener("submit", async function (event) {
            if (!form.checkValidity()) return;
            event.preventDefault();
            var buttons = form.querySelectorAll('button[type="submit"],input[type="submit"]');
            buttons.forEach(function (button) { button.disabled = true; });
            try {
                await apiRequest("/api/content/singleton/setting", {
                    method: "PUT",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify(apiFormPayload(form))
                });
                window.location.href = "index.php?com=setting&act=capnhat&saved=1";
            } catch (error) {
                buttons.forEach(function (button) { button.disabled = false; });
                showApiNotice("Không lưu được cấu hình website: " + error.message, true);
            }
        });
    }

    function setupLanguageManagement() {
        var page = new URL(window.location.href);
        if (page.searchParams.get("com") !== "lang") return;

        if (page.searchParams.get("act") === "man") {
            document.querySelectorAll('a[href*="com=lang"][href*="act=create"]').forEach(function (link) {
                link.addEventListener("click", async function (event) {
                    event.preventDefault();
                    link.classList.add("disabled");
                    try {
                        var result = await apiRequest("/api/languages/compile", { method: "POST" });
                        showApiNotice("Đã tạo " + (result.files || []).length + " tệp ngôn ngữ từ " + result.entries + " dòng.", false);
                    } catch (error) {
                        link.classList.remove("disabled");
                        showApiNotice("Không tạo được tệp ngôn ngữ: " + error.message, true);
                    }
                });
            });
        }
    }

    function setupExcelBridge() {
        var page = new URL(window.location.href);
        if (page.searchParams.get("com") === "export" && page.searchParams.get("act") === "man") {
            var exportForm = document.querySelector('form[action*="com=export"][action*="act=exportExcel"]');
            if (exportForm && !exportForm.dataset.sotaApiBound) {
                exportForm.dataset.sotaApiBound = "1";
                exportForm.addEventListener("submit", async function (event) {
                    event.preventDefault();
                    var button = exportForm.querySelector('button[type="submit"]');
                    if (button) button.disabled = true;
                    try {
                        var query = new URLSearchParams();
                        query.set("type", page.searchParams.get("type") || "");
                        var filters = new FormData(exportForm);
                        ["id_list", "id_cat", "id_item", "id_sub", "id_brand"].forEach(function (field) {
                            var value = filters.get("data[" + field + "]");
                            if (value && Number(value) > 0) query.set(field, String(Number(value)));
                        });
                        var response = await fetch(apiBase() + "/api/exports/products.xlsx?" + query.toString(), { credentials: "include" });
                        if (!response.ok) {
                            var errorBody = {};
                            try { errorBody = await response.json(); } catch (_) {}
                            throw new Error(errorBody.detail || ("FastAPI trả HTTP " + response.status));
                        }
                        var blob = await response.blob();
                        var downloadUrl = URL.createObjectURL(blob);
                        var link = document.createElement("a");
                        link.href = downloadUrl;
                        link.download = "products-" + (page.searchParams.get("type") || "sota").replace(/[^a-zA-Z0-9_-]/g, "-") + ".xlsx";
                        document.body.appendChild(link);
                        link.click();
                        link.remove();
                        URL.revokeObjectURL(downloadUrl);
                    } catch (error) {
                        showApiNotice("Không xuất được Excel: " + error.message, true);
                    } finally {
                        if (button) button.disabled = false;
                    }
                });
            }
        }

        if (page.searchParams.get("com") === "import" && page.searchParams.get("act") === "man") {
            var importForm = document.querySelector('form[action*="com=import"][action*="act=uploadExcel"]');
            if (importForm && !importForm.dataset.sotaApiBound) {
                importForm.dataset.sotaApiBound = "1";
                var dryRun = document.createElement("input");
                dryRun.type = "checkbox";
                dryRun.id = "sota-import-dry-run";
                dryRun.checked = true;
                var dryRunLabel = document.createElement("label");
                dryRunLabel.className = "custom-control-label font-weight-normal";
                dryRunLabel.htmlFor = dryRun.id;
                dryRunLabel.textContent = "Chỉ kiểm tra tệp, không ghi dữ liệu vào DB";
                var dryRunControl = document.createElement("div");
                dryRunControl.className = "custom-control custom-checkbox mt-2";
                dryRunControl.appendChild(dryRun);
                dryRunControl.appendChild(dryRunLabel);
                var importBody = importForm.querySelector(".card-body");
                if (importBody) importBody.appendChild(dryRunControl);
                importForm.addEventListener("submit", async function (event) {
                    event.preventDefault();
                    var fileInput = importForm.querySelector('input[type="file"][name="file-excel"]');
                    var file = fileInput && fileInput.files && fileInput.files[0];
                    if (!file) return showApiNotice("Chọn tệp Excel trước khi import.", true);
                    var button = importForm.querySelector('button[type="submit"]');
                    if (button) button.disabled = true;
                    try {
                        var body = new FormData();
                        body.append("file", file, file.name);
                        var isDryRun = dryRun.checked;
                        var result = await apiRequest("/api/import/products?type=" + encodeURIComponent(page.searchParams.get("type") || "") + "&dry_run=" + String(isDryRun), {
                            method: "POST",
                            body: body
                        });
                        var message = result.dry_run ? "Đã kiểm tra, chưa ghi DB. Dự kiến thêm " + result.inserted + ", cập nhật " + result.updated + " dòng." : "Đã xử lý " + result.rows + " dòng: thêm " + result.inserted + ", cập nhật " + result.updated + ".";
                        if (result.images_skipped) message += " Bỏ qua " + result.images_skipped + " ảnh theo chính sách an toàn.";
                        showApiNotice(message, false);
                        importForm.reset();
                    } catch (error) {
                        showApiNotice("Không import được Excel: " + error.message, true);
                    } finally {
                        if (button) button.disabled = false;
                    }
                });
            }
        }
    }

    function setupAdminProfileNotices() {
        var page = new URL(window.location.href);
        if ((page.searchParams.get("com") || "").toLowerCase() !== "user" || page.searchParams.get("act") !== "admin_edit") return;
        if (page.searchParams.get("saved") === "1") {
            showApiNotice("Đã cập nhật thông tin tài khoản.", false);
            page.searchParams.delete("saved");
            window.history.replaceState({}, "", page.pathname + (page.search ? page.search : "") + page.hash);
        }
    }

    if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", function () { setupAiSettings(); setupOneSignalSettings(); setupSiteSettings(); setupAdminProfileNotices(); setupLanguageManagement(); setupExcelBridge(); });
    else { setupAiSettings(); setupOneSignalSettings(); setupSiteSettings(); setupAdminProfileNotices(); setupLanguageManagement(); setupExcelBridge(); }

    function scopeQuery(scope) {
        var query = new URLSearchParams();
        ["com", "type", "kind", "val"].forEach(function (key) {
            if (scope[key] !== undefined && scope[key] !== null) query.set(key, String(scope[key]));
        });
        if (scope.draft_hash) query.set("draft_hash", scope.draft_hash);
        else query.set("parent_id", String(scope.parent_id || 0));
        return query.toString();
    }

    function decodeParams(value) {
        if (!value) return new URLSearchParams();
        try { return new URLSearchParams(window.atob(value)); }
        catch (_) { return new URLSearchParams(); }
    }

    function filerScope() {
        var input = document.querySelector("#filer-gallery");
        var values = input ? input.dataset : {};
        var params = decodeParams(values.params || "");
        var action = params.get("act") || "";
        var legacyKind = params.get("kind") || "";
        var type = params.get("type") || "";
        var parent = Number(params.get("id") || params.get("idc") || 0);
        return {
            com: params.get("com") || "",
            type: type,
            kind: ["man", "man_list", "photo_multi"].indexOf(legacyKind) >= 0 ? legacyKind : (action.endsWith("_list") ? "man_list" : "man"),
            val: params.get("val") || type,
            parent_id: parent,
            draft_hash: parent > 0 ? "" : (values.hash || "")
        };
    }

    function scopedUrl(path, scope) {
        return path + "?" + scopeQuery(scope);
    }

    function escapeHtml(value) {
        return String(value == null ? "" : value).replace(/[&<>"']/g, function (character) {
            return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[character];
        });
    }

    function filerItem(item, folder, column) {
        var id = Number(item.id);
        var title = escapeHtml(item.tenvi || "");
        var photo = escapeHtml(item.photo || "");
        folder = { product: "product", news: "news", photo: "photo", static: "static" }[folder] || "";
        return '<li class="jFiler-item my-jFiler-item my-jFiler-item-' + id + " " + escapeHtml(column || "") + '" data-id="' + id + '">' +
            '<div class="jFiler-item-container"><div class="jFiler-item-inner"><div class="jFiler-item-thumb"><div class="jFiler-item-thumb-image">' +
            '<img src="../upload/' + escapeHtml(folder) + '/' + photo + '" alt="' + title + '"><i class="fas fa-arrows-alt"></i>' +
            '</div></div><div class="jFiler-item-assets jFiler-row"><ul class="list-inline pull-right d-flex align-items-center justify-content-between">' +
            '<li class="ml-1"><a class="icon-jfi-trash jFiler-item-trash-action my-jFiler-item-trash" data-id="' + id + '" data-folder="' + escapeHtml(folder) + '"></a></li>' +
            '<li class="mr-1"><div class="custom-control custom-checkbox d-inline-block align-middle text-md"><input type="checkbox" class="custom-control-input filer-checkbox" id="filer-checkbox-' + id + '" value="' + id + '"><label for="filer-checkbox-' + id + '" class="custom-control-label font-weight-normal">Chọn</label></div></li>' +
            '</ul></div><input type="number" class="form-control form-control-sm my-jFiler-item-info rounded mb-1" value="' + escapeHtml(item.stt || 0) + '" placeholder="Số thứ tự" data-info="stt" data-id="' + id + '"/>' +
            '<input type="text" class="form-control form-control-sm my-jFiler-item-info rounded" value="' + title + '" placeholder="Tiêu đề" data-info="tieude" data-id="' + id + '"/>' +
            '</div></div></li>';
    }

    window.createSortFiler = function () {
        var element = document.getElementById("jFilerSortable");
        if (!element || typeof Sortable === "undefined") return;
        try { if (window.sortable) window.sortable.destroy(); } catch (_) {}
        window.sortable = new Sortable.create(element, {
            animation: 600,
            disabled: true,
            ghostClass: "ghostclass",
            multiDrag: true,
            selectedClass: "selected",
            forceFallback: false,
            fallbackTolerance: 3,
            onEnd: async function () {
                var scope = filerScope();
                var ids = Array.prototype.map.call(element.querySelectorAll(".my-jFiler-item"), function (item) {
                    return Number(item.dataset.id);
                });
                try {
                    await apiRequest(scopedUrl("/api/galleries/sort", scope), {
                        method: "PATCH",
                        headers: { "Content-Type": "application/json" },
                        body: JSON.stringify({ ids: ids })
                    });
                    await window.refreshFilerIfEmpty();
                } catch (error) { window.alert(error.message); }
            }
        });
    };

    window.refreshFilerIfEmpty = async function () {
        var input = document.querySelector("#filer-gallery");
        if (!input) return;
        var scope = filerScope();
        try {
            var query = new URLSearchParams(scopeQuery(scope));
            query.set("page", "1");
            query.set("page_size", "1000");
            var result = await apiRequest("/api/galleries?" + query.toString());
            var folder = scope.com;
            var column = document.querySelector(".col-filer");
            var html = (result.items || []).map(function (item) { return filerItem(item, folder, column ? column.value : ""); }).join("");
            document.querySelectorAll(".form-group-gallery").forEach(function (item) { item.remove(); });
            var wrapper = document.createElement("div");
            wrapper.className = "form-group form-group-gallery";
            wrapper.innerHTML = '<label class="label-filer">Album hiện tại:</label>' +
                '<div class="action-filer mb-3"><a class="btn btn-sm bg-gradient-primary text-white check-all-filer mr-1"><i class="far fa-square mr-2"></i>Chọn tất cả</a>' +
                '<button type="button" class="btn btn-sm bg-gradient-success text-white sort-filer mr-1"><i class="fas fa-random mr-2"></i>Sắp xếp</button>' +
                '<a class="btn btn-sm bg-gradient-danger text-white delete-all-filer"><i class="far fa-trash-alt mr-2"></i>Xóa tất cả</a></div>' +
                '<div class="alert my-alert alert-sort-filer alert-info text-sm text-white bg-gradient-info"><i class="fas fa-info-circle mr-2"></i>Có thể chọn nhiều hình để di chuyển</div>' +
                '<div class="jFiler-items my-jFiler-items jFiler-row"><ul class="jFiler-items-list jFiler-items-grid row scroll-bar" id="jFilerSortable">' + html + '</ul></div>';
            input.closest(".form-group").insertAdjacentElement("afterend", wrapper);
            window.createSortFiler();
        } catch (error) { window.alert(error.message); }
    };

    window.deleteFiler = async function (value) {
        var id = String(value).split(",")[0];
        var scope = filerScope();
        try {
            await apiRequest(scopedUrl("/api/galleries/" + encodeURIComponent(id), scope), { method: "DELETE" });
            var item = document.querySelector(".my-jFiler-item-" + CSS.escape(id));
            if (item) item.remove();
            if (!document.querySelector(".my-jFiler-item")) {
                var group = document.querySelector(".form-group-gallery");
                if (group) group.remove();
            }
        } catch (error) { window.alert(error.message); }
    };

    window.deleteAllFiler = async function () {
        var ids = Array.prototype.map.call(document.querySelectorAll("input.filer-checkbox:checked"), function (item) { return Number(item.value); });
        if (!ids.length) return;
        try {
            var scope = filerScope();
            await apiRequest(scopedUrl("/api/galleries", scope), {
                method: "DELETE",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ ids: ids })
            });
            await window.refreshFilerIfEmpty();
        } catch (error) { window.alert(error.message); }
    };

    function deleteActionScope(url) {
        return {
            com: url.searchParams.get("com") || "",
            type: url.searchParams.get("type") || "",
            kind: url.searchParams.get("kind") || "man",
            val: url.searchParams.get("val") || url.searchParams.get("type") || "",
            parent_id: Number(url.searchParams.get("idc") || "0")
        };
    }

    function managementListUrl(url) {
        var destination = new URL(url.toString());
        destination.searchParams.set("act", "man_photo");
        destination.searchParams.delete("id");
        destination.searchParams.delete("listid");
        return destination.toString();
    }

    function adminContentRequest(url, bulk) {
        var resource = url.searchParams.get("com") || "";
        var type = url.searchParams.get("type") || "";
        var id = Number(url.searchParams.get("id") || "0");
        var ids = String(url.searchParams.get("listid") || "").split(",").map(Number).filter(function (value) {
            return Number.isInteger(value) && value > 0;
        });
        var taxonomy = /^(product|news)_(list|cat|item|sub|brand|size|doday|mau)$/.test(resource);
        if (!["product", "news"].includes(resource) && !taxonomy) return null;
        if (!type) throw new Error("Thiếu loại nội dung cần xóa");
        if (bulk && !ids.length) throw new Error("Bạn hãy chọn ít nhất 1 mục để xóa");
        if (!bulk && !id) throw new Error("Thiếu ID nội dung cần xóa");
        var base = taxonomy ? "/api/catalog/" : "/api/content/";
        var path = base + resource + (bulk ? "" : "/" + id);
        var query = "?type=" + encodeURIComponent(type);
        return apiRequest(path + query, {
            method: "DELETE",
            headers: bulk ? { "Content-Type": "application/json" } : undefined,
            body: bulk ? JSON.stringify({ ids: ids, type: type }) : undefined
        });
    }

    function taxonomyDeleteRequest(url, bulk) {
        var component = url.searchParams.get("com") || "";
        var action = url.searchParams.get("act") || "";
        var suffix = action.replace(/^delete_/, "");
        var supported = component === "product"
            ? ["list", "cat", "item", "sub", "brand", "size", "doday", "mau"]
            : component === "news" ? ["list", "cat", "item", "sub"] : [];
        if (!action.startsWith("delete_") || supported.indexOf(suffix) < 0) return null;
        var type = url.searchParams.get("type") || "";
        var ids = bulk
            ? String(url.searchParams.get("listid") || "").split(",").map(Number).filter(function (value) { return Number.isInteger(value) && value > 0; })
            : [Number(url.searchParams.get("id") || "0")];
        if (!type) throw new Error("Thiếu loại nội dung cần xóa");
        if (bulk && !ids.length) throw new Error("Bạn hãy chọn ít nhất 1 mục để xóa");
        if (!bulk && !ids[0]) throw new Error("Thiếu ID danh mục cần xóa");
        var path = "/api/catalog/" + component + "_" + suffix;
        if (!bulk) path += "/" + ids[0] + "?type=" + encodeURIComponent(type);
        return apiRequest(path, {
            method: "DELETE",
            headers: bulk ? { "Content-Type": "application/json" } : undefined,
            body: bulk ? JSON.stringify({ ids: ids, type: type }) : undefined
        });
    }

    function orderDeleteRequest(url, bulk) {
        if ((url.searchParams.get("com") || "") !== "order") return null;
        var ids = bulk
            ? String(url.searchParams.get("listid") || "").split(",").map(Number).filter(function (value) { return Number.isInteger(value) && value > 0; })
            : [Number(url.searchParams.get("id") || "0")];
        if (bulk && !ids.length) throw new Error("Bạn hãy chọn ít nhất 1 đơn hàng");
        if (!bulk && !ids[0]) throw new Error("Thiếu mã đơn hàng cần xóa");
        return apiRequest(bulk ? "/api/orders" : "/api/orders/" + ids[0], {
            method: "DELETE",
            headers: bulk ? { "Content-Type": "application/json" } : undefined,
            body: bulk ? JSON.stringify({ ids: ids }) : undefined
        });
    }

    function accountDeleteRequest(url, bulk) {
        if ((url.searchParams.get("com") || "").toLowerCase() !== "user") return null;
        var action = url.searchParams.get("act") || "";
        var resource = action === "delete_admin" ? "user" : action === "delete" ? "member" : "";
        if (!resource) return null;
        var ids = bulk
            ? String(url.searchParams.get("listid") || "").split(",").map(Number).filter(function (value) { return Number.isInteger(value) && value > 0; })
            : [Number(url.searchParams.get("id") || "0")];
        if (bulk && !ids.length) throw new Error("Bạn hãy chọn ít nhất 1 tài khoản");
        if (!bulk && !ids[0]) throw new Error("Thiếu tài khoản cần xóa");
        return apiRequest(bulk ? "/api/admin/accounts/" + resource : "/api/admin/accounts/" + resource + "/" + ids[0], {
            method: "DELETE",
            headers: bulk ? { "Content-Type": "application/json" } : undefined,
            body: bulk ? JSON.stringify({ ids: ids }) : undefined
        });
    }

    function permissionGroupDeleteRequest(url, bulk) {
        if ((url.searchParams.get("com") || "").toLowerCase() !== "user" || url.searchParams.get("act") !== "delete_permission_group") return null;
        var ids = bulk
            ? String(url.searchParams.get("listid") || "").split(",").map(Number).filter(function (value) { return Number.isInteger(value) && value > 0; })
            : [Number(url.searchParams.get("id") || "0")];
        if (bulk && !ids.length) throw new Error("Bạn hãy chọn ít nhất 1 nhóm quyền");
        if (!bulk && !ids[0]) throw new Error("Thiếu nhóm quyền cần xóa");
        return apiRequest(bulk ? "/api/admin/permission-groups" : "/api/admin/permission-groups/" + ids[0], {
            method: "DELETE",
            headers: bulk ? { "Content-Type": "application/json" } : undefined,
            body: bulk ? JSON.stringify({ ids: ids }) : undefined
        });
    }

    function genericDeleteRequest(url, bulk) {
        var component = (url.searchParams.get("com") || "").toLowerCase();
        var action = url.searchParams.get("act") || "";
        var resource = "";
        if (component === "pushonesignal" && action === "delete") resource = "pushonesignal";
        if (component === "places" && /^delete_(city|district|wards|street)$/.test(action)) resource = action.slice("delete_".length);
        if (!resource) return null;
        var ids = bulk
            ? String(url.searchParams.get("listid") || "").split(",").map(Number).filter(function (value) { return Number.isInteger(value) && value > 0; })
            : [Number(url.searchParams.get("id") || "0")];
        if (bulk && !ids.length) throw new Error("Bạn hãy chọn ít nhất một mục để xóa");
        if (!bulk && !ids[0]) throw new Error("Thiếu mục cần xóa");
        return apiRequest(bulk ? "/api/resources/" + resource : "/api/resources/" + resource + "/" + ids[0], {
            method: "DELETE",
            headers: bulk ? { "Content-Type": "application/json" } : undefined,
            body: bulk ? JSON.stringify({ ids: ids }) : undefined
        });
    }

    var phpDeleteItem = window.deleteItem;
    window.deleteItem = function (value) {
        var url;
        try { url = new URL(value, window.location.href); } catch (_) { return phpDeleteItem(value); }
        if (url.searchParams.get("act") === "delete") {
            var contentRequest;
            try { contentRequest = adminContentRequest(url, false); }
            catch (error) { return window.alert(error.message); }
            if (contentRequest) {
                contentRequest.then(function () { window.location.reload(); })
                    .catch(function (error) { window.alert(error.message); });
                return;
            }
            var orderRequest;
            try { orderRequest = orderDeleteRequest(url, false); }
            catch (error) { return window.alert(error.message); }
            if (orderRequest) {
                orderRequest.then(function () { window.location.reload(); })
                    .catch(function (error) { window.alert(error.message); });
                return;
            }
        }
        if (/^delete_(list|cat|item|sub|brand|size|doday|mau)$/.test(url.searchParams.get("act") || "")) {
            var taxonomyRequest;
            try { taxonomyRequest = taxonomyDeleteRequest(url, false); }
            catch (error) { return window.alert(error.message); }
            if (taxonomyRequest) {
                taxonomyRequest.then(function () { window.location.reload(); })
                    .catch(function (error) { window.alert(error.message); });
                return;
            }
        }
        var accountRequest;
        try { accountRequest = accountDeleteRequest(url, false); }
        catch (error) { return window.alert(error.message); }
        if (accountRequest) {
            accountRequest.then(function () { window.location.reload(); })
                .catch(function (error) { window.alert(error.message); });
            return;
        }
        var permissionRequest;
        try { permissionRequest = permissionGroupDeleteRequest(url, false); }
        catch (error) { return window.alert(error.message); }
        if (permissionRequest) {
            permissionRequest.then(function () { window.location.reload(); })
                .catch(function (error) { window.alert(error.message); });
            return;
        }
        var genericRequest;
        try { genericRequest = genericDeleteRequest(url, false); }
        catch (error) { return window.alert(error.message); }
        if (genericRequest) {
            genericRequest.then(function () { window.location.reload(); })
                .catch(function (error) { window.alert(error.message); });
            return;
        }
        if (url.searchParams.get("act") !== "delete_photo") return phpDeleteItem(value);
        var scope = deleteActionScope(url);
        var id = Number(url.searchParams.get("id") || "0");
        if (!id || !scope.type) return window.alert("Thiếu thông tin ảnh cần xóa");
        var request;
        if (scope.com === "photo") {
            request = apiRequest("/api/photos/" + id + "?type=" + encodeURIComponent(scope.type), { method: "DELETE" });
        } else if (["product", "news"].indexOf(scope.com) >= 0) {
            request = apiRequest(scopedUrl("/api/galleries/" + id, scope), { method: "DELETE" });
        } else {
            return phpDeleteItem(value);
        }
        request.then(function () { window.location.assign(managementListUrl(url)); })
            .catch(function (error) { window.alert(error.message); });
    };

    var phpDeleteAll = window.deleteAll;
    window.deleteAll = function (value) {
        var url;
        try { url = new URL(value, window.location.href); } catch (_) { return phpDeleteAll(value); }
        if (url.searchParams.get("act") === "delete") {
            var contentRequest;
            try { contentRequest = adminContentRequest(url, true); }
            catch (error) { return window.alert(error.message); }
            if (contentRequest) {
                contentRequest.then(function () { window.location.reload(); })
                    .catch(function (error) { window.alert(error.message); });
                return;
            }
            var orderRequest;
            try { orderRequest = orderDeleteRequest(url, true); }
            catch (error) { return window.alert(error.message); }
            if (orderRequest) {
                orderRequest.then(function () { window.location.reload(); })
                    .catch(function (error) { window.alert(error.message); });
                return;
            }
        }
        if (/^delete_(list|cat|item|sub|brand|size|doday|mau)$/.test(url.searchParams.get("act") || "")) {
            var taxonomyRequest;
            try { taxonomyRequest = taxonomyDeleteRequest(url, true); }
            catch (error) { return window.alert(error.message); }
            if (taxonomyRequest) {
                taxonomyRequest.then(function () { window.location.reload(); })
                    .catch(function (error) { window.alert(error.message); });
                return;
            }
        }
        var accountRequest;
        try { accountRequest = accountDeleteRequest(url, true); }
        catch (error) { return window.alert(error.message); }
        if (accountRequest) {
            accountRequest.then(function () { window.location.reload(); })
                .catch(function (error) { window.alert(error.message); });
            return;
        }
        var permissionRequest;
        try { permissionRequest = permissionGroupDeleteRequest(url, true); }
        catch (error) { return window.alert(error.message); }
        if (permissionRequest) {
            permissionRequest.then(function () { window.location.reload(); })
                .catch(function (error) { window.alert(error.message); });
            return;
        }
        var genericRequest;
        try { genericRequest = genericDeleteRequest(url, true); }
        catch (error) { return window.alert(error.message); }
        if (genericRequest) {
            genericRequest.then(function () { window.location.reload(); })
                .catch(function (error) { window.alert(error.message); });
            return;
        }
        if (url.searchParams.get("act") !== "delete_photo") return phpDeleteAll(value);
        var scope = deleteActionScope(url);
        var ids = Array.prototype.map.call(document.querySelectorAll("input.select-checkbox:checked"), function (item) { return Number(item.value); });
        if (!ids.length) return window.alert("Bạn hãy chọn ít nhất 1 mục để xóa");
        var request;
        if (scope.com === "photo") {
            request = apiRequest("/api/photos?type=" + encodeURIComponent(scope.type), {
                method: "DELETE",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ ids: ids })
            });
        } else if (["product", "news"].indexOf(scope.com) >= 0) {
            request = apiRequest(scopedUrl("/api/galleries", scope), {
                method: "DELETE",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ ids: ids })
            });
        } else {
            return phpDeleteAll(value);
        }
        request.then(function () { window.location.assign(managementListUrl(url)); })
            .catch(function (error) { window.alert(error.message); });
    };

    function uploadMedia(file, bucket) {
        var form = new FormData();
        form.append("bucket", bucket);
        form.append("file", file, file.name);
        return apiRequest("/api/media/upload", { method: "POST", body: form });
    }

    function inputFile(formData, name) {
        var value = formData.get(name);
        return value && typeof value.name === "string" && value.name && Number(value.size) > 0 ? value : null;
    }

    function parseGroup(formData) {
        var groups = {};
        formData.forEach(function (value, name) {
            var match = /^dataMulti\[(\d+)\]\[([^\]]+)\]$/.exec(name);
            if (!match) return;
            groups[match[1]] = groups[match[1]] || {};
            groups[match[1]][match[2]] = value;
        });
        return groups;
    }

    function parsePhpFields(formData, rootName) {
        var output = {};
        var prefix = rootName + "[";
        formData.forEach(function (value, name) {
            if (name.indexOf(prefix) !== 0 || (typeof File !== "undefined" && value instanceof File)) return;
            var tokens = [];
            var matcher = /\[([^\]]+)\]/g;
            var match;
            while ((match = matcher.exec(name.slice(rootName.length))) !== null) tokens.push(match[1]);
            if (!tokens.length || tokens.some(function (key) { return ["__proto__", "constructor", "prototype"].indexOf(key) >= 0; })) return;
            var current = output;
            tokens.forEach(function (key, index) {
                if (index === tokens.length - 1) {
                    if (Object.prototype.hasOwnProperty.call(current, key)) {
                        if (!Array.isArray(current[key])) current[key] = [current[key]];
                        current[key].push(value);
                    } else current[key] = value;
                    return;
                }
                if (!current[key] || typeof current[key] !== "object" || Array.isArray(current[key])) current[key] = {};
                current = current[key];
            });
        });
        return output;
    }

    function syncEditors(form) {
        if (!window.CKEDITOR || !window.CKEDITOR.instances) return;
        Object.keys(window.CKEDITOR.instances).forEach(function (key) {
            var editor = window.CKEDITOR.instances[key];
            if (editor.element && editor.element.$ && editor.element.$.form === form) editor.updateElement();
        });
    }

    function sotaSlug(value) {
        var slug = String(value || "").toLowerCase();
        if (typeof slug.normalize === "function") slug = slug.normalize("NFD").replace(/[\u0300-\u036f]/g, "");
        return slug.replace(/đ/g, "d").replace(/[^a-z0-9-\s]/g, "").replace(/[\s]+/g, "-").replace(/-{2,}/g, "-").replace(/^-+|-+$/g, "");
    }

    async function uploadNamedFile(formData, sourceName, bucket, target, data) {
        var file = inputFile(formData, sourceName);
        if (file) data[target] = (await uploadMedia(file, bucket)).filename;
    }

    async function draftGalleryHash(form, formData, component, type, kind) {
        var hash = String(formData.get("hash") || "");
        if (!hash || !form.querySelector("#filer-gallery")) return "";
        var query = new URLSearchParams({ com: component, type: type, kind: kind, val: type, draft_hash: hash, page: "1", page_size: "1" });
        var result = await apiRequest("/api/galleries?" + query.toString());
        return Number(result.total || 0) > 0 ? hash : "";
    }

    function adminReturnUrl(actionUrl, component, action, id, keepEditing) {
        var destination = new URL(actionUrl.toString());
        var listAction = action.replace(/^save_/, "man_");
        if (action === "save" || action === "save_copy") listAction = "man";
        if (["static", "seopage", "setting"].indexOf(component) >= 0) listAction = "capnhat";
        if (keepEditing) {
            listAction = ["static", "seopage", "setting"].indexOf(component) >= 0 ? "capnhat" : action === "save" || action === "save_copy" ? "edit" : action.replace(/^save_/, "edit_");
            if (id) destination.searchParams.set("id", String(id));
        } else destination.searchParams.delete("id");
        destination.searchParams.set("act", listAction);
        destination.searchParams.delete("listid");
        return destination.toString();
    }

    async function saveAdminForm(form, actionUrl, submitter) {
        syncEditors(form);
        var formData = new FormData(form);
        var component = (actionUrl.searchParams.get("com") || "").toLowerCase();
        var action = actionUrl.searchParams.get("act") || "";
        var type = actionUrl.searchParams.get("type") || "";
        var recordId = Number(formData.get("id") || actionUrl.searchParams.get("id") || "0");
        var data = parsePhpFields(formData, "data");
        var seo = parsePhpFields(formData, "dataSeo");
        var method = "POST";
        var path = "";
        var body = { data: data };
        var galleryHash = "";

        if (form.querySelector('[name="data[hienthi]"]')) data.hienthi = formData.has("data[hienthi]") ? 1 : 0;
        if (component === "product") {
            ["mau_group", "size_group", "doday_group", "tags_group"].forEach(function (field) {
                var values = formData.getAll(field + "[]").map(Number).filter(function (value) { return Number.isInteger(value) && value > 0; });
                data[{ mau_group: "id_mau", size_group: "id_size", doday_group: "id_doday", tags_group: "id_tags" }[field]] = values.join(",");
            });
            ["gia", "giamoi", "giakm"].forEach(function (field) {
                if (!data[field]) data[field] = "0";
                data[field] = String(data[field]).replace(/,/g, "");
            });
        }
        if (component === "news") {
            var newsTags = formData.getAll("tags_group[]").map(Number).filter(function (value) { return Number.isInteger(value) && value > 0; });
            if (newsTags.length || form.querySelector('[name="tags_group[]"]')) data.id_tags = newsTags.join(",");
            var options = parsePhpFields(formData, "options");
            if (Object.keys(options).length) data.options = JSON.stringify(options);
        }

        if (component === "product" || component === "news") {
            if (action === "save" || action === "save_copy") {
                await uploadNamedFile(formData, "file", component, "photo", data);
                if (component === "news") await uploadNamedFile(formData, "file1", component, "icon", data);
                await uploadNamedFile(formData, "taptin", "file", "taptin", data);
                await uploadNamedFile(formData, "file-taptin", "file", "taptin", data);
                if (data.tenvi && !data.tenkhongdauvi) data.tenkhongdauvi = sotaSlug(formData.get("slugvi") || data.tenvi);
                if (data.tenen && !data.tenkhongdauen) data.tenkhongdauen = sotaSlug(formData.get("slugen") || data.tenen);
                body.seo = seo;
                galleryHash = await draftGalleryHash(form, formData, component, type, "man");
                if (galleryHash) body.gallery_hash = galleryHash;
                var ratingFloor = Number(formData.get("ma_rank") || "0");
                if (component === "product" && ratingFloor >= 2 && ratingFloor <= 5) body.rating_floor = ratingFloor;
                method = action === "save_copy" || !recordId ? "POST" : "PATCH";
                path = "/api/content/" + component + (method === "PATCH" ? "/" + recordId : "") + "?type=" + encodeURIComponent(type);
            } else if (/^save_(cat|list|item|sub|brand|size|doday|mau)$/.test(action)) {
                var taxonomySuffix = action.slice("save_".length);
                var taxonomy = component + "_" + taxonomySuffix;
                await uploadNamedFile(formData, "file", component, "photo", data);
                if (data.tenvi && !data.tenkhongdauvi) data.tenkhongdauvi = sotaSlug(formData.get("slugvi") || data.tenvi);
                if (data.tenen && !data.tenkhongdauen) data.tenkhongdauen = sotaSlug(formData.get("slugen") || data.tenen);
                body.seo = seo;
                galleryHash = taxonomySuffix === "list" ? await draftGalleryHash(form, formData, component, type, "man_list") : "";
                if (galleryHash) body.gallery_hash = galleryHash;
                method = recordId ? "PATCH" : "POST";
                path = "/api/catalog/" + taxonomy + (method === "PATCH" ? "/" + recordId : "") + "?type=" + encodeURIComponent(type);
            }
        } else if (["static", "seopage", "setting"].indexOf(component) >= 0 && action === "save") {
            var imageBucket = component === "static" ? "news" : component;
            await uploadNamedFile(formData, "file", imageBucket, "photo", data);
            if (component === "static") await uploadNamedFile(formData, "file1", "news", "photo1", data);
            await uploadNamedFile(formData, "file-taptin", "file", "taptin", data);
            await uploadNamedFile(formData, "taptin", "file", "taptin", data);
            await uploadNamedFile(formData, "banner", component, "banner", data);
            if (component === "static" && data.tenvi && !data.tenkhongdauvi) data.tenkhongdauvi = sotaSlug(formData.get("slugvi") || data.tenvi);
            if (component === "static" && data.tenen && !data.tenkhongdauen) data.tenkhongdauen = sotaSlug(formData.get("slugen") || data.tenen);
            body.seo = seo;
            path = "/api/content/singleton/" + component + (type ? "?type=" + encodeURIComponent(type) : "");
            method = "PUT";
        } else if (component === "order" && action === "save" && recordId > 0) {
            path = "/api/orders/" + recordId;
            method = "PATCH";
        } else if (component === "places" && /^save_(city|district|wards|street)$/.test(action)) {
            var placeKind = action.slice("save_".length);
            path = "/api/resources/" + placeKind + (recordId ? "/" + recordId : "");
            method = recordId ? "PATCH" : "POST";
        } else if (component === "pushonesignal" && action === "save") {
            await uploadNamedFile(formData, "file", "sync", "photo", data);
            data.date = Math.floor(Date.now() / 1000);
            path = "/api/resources/pushonesignal" + (recordId ? "/" + recordId : "");
            method = recordId ? "PATCH" : "POST";
        } else if (component === "user" && (action === "save_admin" || action === "save")) {
            var accountResource = action === "save_admin" ? "user" : "member";
            var password = String(data.password || "");
            delete data.password;
            if (form.querySelector('[name="data[hienthi]"]')) data.hienthi = formData.has("data[hienthi]") ? 1 : 0;
            if (password && password !== String(formData.get("confirm_password") || "")) throw new Error("Xác nhận mật khẩu không khớp");
            if (!recordId && !password) throw new Error("Tài khoản mới cần có mật khẩu");
            if (data.username === undefined && accountResource === "user" && action === "save_admin") {
                data = parsePhpFields(formData, "data");
                password = String(data.password || "");
                delete data.password;
                if (form.querySelector('[name="data[hienthi]"]')) data.hienthi = formData.has("data[hienthi]") ? 1 : 0;
            }
            body = { data: data, password: password || null };
            path = "/api/admin/accounts/" + accountResource + (recordId ? "/" + recordId : "");
            method = recordId ? "PATCH" : "POST";
        } else if (component === "user" && action === "save_permission_group") {
            body = { data: data, permissions: formData.getAll("dataQuyen[]").map(String) };
            path = "/api/admin/permission-groups" + (recordId ? "/" + recordId : "");
            method = recordId ? "PATCH" : "POST";
        } else if (component === "user" && action === "admin_edit") {
            if (actionUrl.searchParams.get("changepass") === "1") {
                var currentPassword = String(formData.get("old-password") || "");
                var newPassword = String(formData.get("new-password") || "");
                var renewPassword = String(formData.get("renew-password") || "");
                if (!currentPassword) throw new Error("Vui lòng nhập mật khẩu cũ");
                if (!newPassword) throw new Error("Vui lòng nhập mật khẩu mới");
                if (!renewPassword) throw new Error("Vui lòng nhập lại mật khẩu mới");
                if (newPassword !== renewPassword) throw new Error("Nhập lại mật khẩu mới không khớp");
                if (newPassword.length < 12) throw new Error("Mật khẩu mới cần có ít nhất 12 ký tự");
                await apiRequest("/api/auth/change-password", {
                    method: "POST", headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ current_password: currentPassword, new_password: newPassword })
                });
            } else {
                path = "/api/auth/profile";
                method = "PATCH";
            }
        } else {
            return false;
        }

        if (!path && component === "user" && action === "admin_edit" && actionUrl.searchParams.get("changepass") === "1") {
            var reloginMessage = "Đã đổi mật khẩu thành công. Vui lòng đăng nhập lại bằng mật khẩu mới.";
            if (window.Swal && typeof window.Swal.fire === "function") {
                await window.Swal.fire({ text: reloginMessage, icon: "success", confirmButtonText: "Đăng nhập lại" });
            } else {
                window.alert(reloginMessage);
            }
            window.location.assign("index.php?com=user&act=login");
            return true;
        }
        if (!path) return false;
        var result = await apiRequest(path, {
            method: method,
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(body)
        });
        var savedId = Number(result.id || recordId || 0);
        var keepEditing = !!(submitter && submitter.name === "save-here");
        if (component === "user" && (action === "save_admin" || action === "save")) {
            var accountPage = action === "save_admin" ? "man_admin" : "man";
            window.location.assign("index.php?com=user&act=" + accountPage);
        } else if (component === "user" && action === "save_permission_group") {
            window.location.assign("index.php?com=user&act=permission_group");
        } else if (component === "user" && action === "admin_edit") {
            window.location.assign("index.php?com=user&act=admin_edit&saved=1");
        } else window.location.assign(adminReturnUrl(actionUrl, component, action, savedId, keepEditing));
        return true;
    }

    function formScope(url, formData) {
        var params = url.searchParams;
        var type = params.get("type") || "";
        var parent = Number(params.get("idc") || "0");
        var draftHash = parent > 0 ? "" : String(formData.get("hash") || "");
        return {
            com: params.get("com") || "",
            type: type,
            kind: params.get("kind") || "man",
            val: params.get("val") || type,
            parent_id: parent,
            draft_hash: draftHash
        };
    }

    function jsonScope(scope) {
        var data = { com: scope.com, type: scope.type, kind: scope.kind, val: scope.val };
        if (scope.draft_hash) data.draft_hash = scope.draft_hash;
        else data.parent_id = scope.parent_id;
        return data;
    }

    async function uploadAttachment(file) {
        if (!file) return "";
        var uploaded = await uploadMedia(file, "file");
        return uploaded.filename;
    }

    async function saveGalleryForm(form, actionUrl) {
        var formData = new FormData(form);
        var scope = formScope(actionUrl, formData);
        var recordId = Number(formData.get("id") || "0");
        if (!scope.com || !scope.type) throw new Error("Thiếu thông tin scope gallery");
        var saved = 0;
        var failures = [];

        if (recordId > 0) {
            var fields = {};
            formData.forEach(function (value, name) {
                var match = /^data\[([^\]]+)\]$/.exec(name);
                if (match) fields[match[1]] = value;
            });
            fields.hienthi = formData.has("data[hienthi]") ? 1 : 0;
            if (fields.stt !== undefined) {
                var parsedStt = fields.stt === "" ? 0 : Number(fields.stt);
                if (!Number.isInteger(parsedStt) || parsedStt < 0) throw new Error("Số thứ tự không hợp lệ");
                fields.stt = parsedStt;
            }
            if (fields.id_mau !== undefined) fields.id_mau = Number(fields.id_mau) || 0;
            var image = inputFile(formData, "file");
            var attachment = inputFile(formData, "file-taptin");
            if (image) fields.photo = (await uploadMedia(image, scope.com)).filename;
            if (attachment) fields.taptin = await uploadAttachment(attachment);
            await apiRequest(scopedUrl("/api/galleries/" + recordId, scope), {
                method: "PATCH",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ data: fields })
            });
            saved = 1;
        } else {
            var common = {};
            formData.forEach(function (value, name) {
                var match = /^data\[([^\]]+)\]$/.exec(name);
                if (match) common[match[1]] = value;
            });
            var groups = parseGroup(formData);
            for (var index of Object.keys(groups).sort(function (a, b) { return Number(a) - Number(b); })) {
                var data = Object.assign({}, common, groups[index]);
                data.hienthi = Object.prototype.hasOwnProperty.call(groups[index], "hienthi") ? 1 : 0;
                if (data.stt !== undefined && data.stt !== "") data.stt = Number(data.stt);
                var imageInputExists = !!form.querySelector('[name="file' + index + '"]');
                var image = inputFile(formData, "file" + index);
                var attachment = inputFile(formData, "file-taptin" + index);
                try {
                    if (attachment) data.taptin = await uploadAttachment(attachment);
                    if (imageInputExists && !image) throw new Error("Chưa chọn hình ở mục " + (Number(index) + 1));
                    if (image) {
                        var uploadForm = new FormData();
                        uploadForm.append("file", image, image.name);
                        Object.keys(jsonScope(scope)).forEach(function (key) { uploadForm.append(key, jsonScope(scope)[key]); });
                        uploadForm.append("title", data.tenvi || "");
                        var created = await apiRequest("/api/galleries/upload", { method: "POST", body: uploadForm });
                        delete data.tenvi;
                        if (Object.keys(data).length) {
                            await apiRequest(scopedUrl("/api/galleries/" + created.id, scope), {
                                method: "PATCH",
                                headers: { "Content-Type": "application/json" },
                                body: JSON.stringify({ data: data })
                            });
                        }
                        saved++;
                    } else {
                        var hasText = Object.keys(data).some(function (key) {
                            return key.indexOf("ten") === 0 && String(data[key] || "").trim() !== "";
                        });
                        if (!hasText && !String(data.link_video || "").trim()) continue;
                        var createdRows = await apiRequest(scopedUrl("/api/galleries", scope), {
                            method: "POST",
                            headers: { "Content-Type": "application/json" },
                            body: JSON.stringify({ items: [data] })
                        });
                        if (createdRows.created) saved += createdRows.created;
                    }
                } catch (error) { failures.push(error.message); }
            }
        }
        if (!saved) throw new Error(failures.join("\n") || "Không có dữ liệu để lưu");
        if (failures.length) window.alert("Đã lưu " + saved + " mục. Các mục lỗi:\n" + failures.join("\n"));
        var destination = new URL(actionUrl.toString());
        destination.searchParams.set("act", "man_photo");
        destination.searchParams.delete("id");
        window.location.assign(destination.toString());
    }

    async function savePhotoManagerForm(form, actionUrl) {
        var formData = new FormData(form);
        var type = actionUrl.searchParams.get("type") || "";
        var recordId = Number(formData.get("id") || "0");
        if (!type) throw new Error("Thiếu loại ảnh cần lưu");
        var saved = 0;
        if (recordId > 0) {
            var fields = {};
            formData.forEach(function (value, name) {
                var match = /^data\[([^\]]+)\]$/.exec(name);
                if (match) fields[match[1]] = value;
            });
            fields.hienthi = formData.has("data[hienthi]") ? 1 : 0;
            if (fields.stt !== undefined) {
                var parsedPhotoStt = fields.stt === "" ? 0 : Number(fields.stt);
                if (!Number.isInteger(parsedPhotoStt) || parsedPhotoStt < 0) throw new Error("Số thứ tự không hợp lệ");
                fields.stt = parsedPhotoStt;
            }
            var image = inputFile(formData, "file");
            if (image) fields.photo = (await uploadMedia(image, "photo")).filename;
            await apiRequest("/api/photos/" + recordId + "?type=" + encodeURIComponent(type), {
                method: "PATCH",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ data: fields })
            });
            saved = 1;
        } else {
            var groups = parseGroup(formData);
            for (var index of Object.keys(groups).sort(function (a, b) { return Number(a) - Number(b); })) {
                var data = Object.assign({}, groups[index]);
                data.hienthi = Object.prototype.hasOwnProperty.call(groups[index], "hienthi") ? 1 : 0;
                if (data.stt !== undefined && data.stt !== "") data.stt = Number(data.stt);
                var imageInputExists = !!form.querySelector('[name="file' + index + '"]');
                var image = inputFile(formData, "file" + index);
                if (image) data.photo = (await uploadMedia(image, "photo")).filename;
                var hasContent = !!(data.tenvi || data.link || data.link_video || imageInputExists);
                if (!hasContent) continue;
                await apiRequest("/api/photos?type=" + encodeURIComponent(type), {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ data: data })
                });
                saved++;
            }
        }
        if (!saved) throw new Error("Không có dữ liệu ảnh để lưu");
        var destination = new URL(actionUrl.toString());
        destination.searchParams.set("act", "man_photo");
        destination.searchParams.delete("id");
        window.location.assign(destination.toString());
    }

    document.addEventListener("change", function (event) {
        var select = event.target;
        if (!(select instanceof HTMLSelectElement) || !select.matches(".select-category")) return;
        var table = String(select.dataset.table || "").replace(/^table_/, "");
        if (!["product_cat", "product_item", "product_sub", "news_cat", "news_item", "news_sub"].includes(table)) return;
        event.preventDefault();
        event.stopImmediatePropagation();
        var level = Number(select.dataset.level || "0");
        var childId = String(select.dataset.child || "");
        var child = document.getElementById(childId);
        if (!child || !Number.isInteger(level) || level < 0 || level > 2) return;
        var query = new URLSearchParams({
            table: table,
            level: String(level),
            parent_id: String(Number(select.value) || 0),
            type: String(select.dataset.type || "")
        });
        var resetIds = level === 0 ? ["id_cat", "id_item", "id_sub"] : level === 1 ? ["id_item", "id_sub"] : ["id_sub"];
        resetIds.forEach(function (id) {
            var element = document.getElementById(id);
            if (element) element.replaceChildren(new Option("Chọn danh mục", "0"));
        });
        apiRequest("/api/admin/categories?" + query.toString()).then(function (result) {
            child.replaceChildren(new Option("Chọn danh mục", "0"));
            (result.items || []).forEach(function (item) {
                child.add(new Option(String(item.label || ""), String(item.id)));
            });
        }).catch(function (error) { window.alert(error.message); });
    }, true);

    document.addEventListener("change", function (event) {
        var select = event.target;
        if (!(select instanceof HTMLSelectElement) || !select.matches(".select-place")) return;
        var table = String(select.dataset.table || "").replace(/^table_/, "");
        if (!["district", "wards", "street"].includes(table)) return;
        event.preventDefault();
        event.stopImmediatePropagation();
        var level = Number(select.dataset.level || "0");
        var child = document.getElementById(String(select.dataset.child || ""));
        if (!child || !Number.isInteger(level) || level < 0 || level > 2) return;
        var parentId = Number(select.value) || 0;
        var resetIds = level === 0 ? ["id_district", "id_wards", "id_street"] : level === 1 ? ["id_wards", "id_street"] : ["id_street"];
        resetIds.forEach(function (id) {
            var element = document.getElementById(id);
            if (element) element.replaceChildren(new Option("Chọn danh mục", "0"));
        });
        if (!parentId) {
            child.replaceChildren(new Option("Chọn danh mục", "0"));
            return;
        }
        var query = new URLSearchParams({ table: table, level: String(level), parent_id: String(parentId) });
        apiRequest("/api/admin/places?" + query.toString()).then(function (result) {
            child.replaceChildren(new Option("Chọn danh mục", "0"));
            (result.items || []).forEach(function (item) { child.add(new Option(String(item.label || ""), String(item.id))); });
        }).catch(function (error) { window.alert(error.message); });
    }, true);

    function isTypeScopedInlineResource(resource) {
        return /^(product|news)_(list|cat|item|sub|brand|size|doday|mau)$/.test(resource)
            || ["product", "news", "photo", "tags", "contact", "newsletter"].indexOf(resource) >= 0;
    }

    function resolveInlineType(page, resource) {
        var currentType = page.searchParams.get("type") || "";
        if (!currentType && resource === "contact") return "contact";
        return currentType;
    }

    document.addEventListener("click", function (event) {
        var checkbox = event.target.closest && event.target.closest(".show-checkbox");
        if (!checkbox) return;
        var resource = String(checkbox.dataset.table || "").replace(/^table_/, "");
        var id = Number(checkbox.dataset.id || "0");
        var field = String(checkbox.dataset.loai || "hienthi");
        if (!resource || !id || !["hienthi", "noibat", "tinhtrang"].includes(field)) return;
        event.stopPropagation();
        event.stopImmediatePropagation();
        var checkedState = checkbox.checked;
        var page = new URL(window.location.href);
        if (resource === "gallery") {
            var galleryScope = deleteActionScope(page);
            if (!galleryScope.com || !galleryScope.type) {
                checkbox.checked = !checkedState;
                window.alert("Thiếu thông tin scope gallery");
                return;
            }
            var galleryPatch = {};
            galleryPatch[field] = checkedState ? 1 : 0;
            apiRequest(scopedUrl("/api/galleries/" + id, galleryScope), {
                method: "PATCH",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ data: galleryPatch })
            }).catch(function (error) {
                checkbox.checked = !checkedState;
                window.alert(error.message);
            });
            return;
        }
        var payload = { resource: resource, id: id, field: field };
        if (isTypeScopedInlineResource(resource)) payload.type = resolveInlineType(page, resource);
        apiRequest("/api/admin/status", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload)
        }).then(function (result) {
            if (result && typeof result.value === "number") checkbox.checked = result.value > 0;
            if ((resource === "contact" || resource === "newsletter") && typeof window.sotaRefreshNotifications === "function") {
                window.sotaRefreshNotifications();
            }
        }).catch(function (error) {
            checkbox.checked = !checkedState;
            window.alert(error.message);
        });
    }, true);

    document.addEventListener("change", function (event) {
        var input = event.target;
        if (!(input instanceof HTMLInputElement) || !input.matches("input.update-stt")) return;
        var resource = String(input.dataset.table || "").replace(/^table_/, "");
        var id = Number(input.dataset.id || "0");
        var value = Number(input.value);
        if (!resource || !id || !Number.isInteger(value) || value < 0) return;
        event.preventDefault();
        event.stopImmediatePropagation();
        var page = new URL(window.location.href);
        if (resource === "gallery") {
            var galleryScope = deleteActionScope(page);
            if (!galleryScope.com || !galleryScope.type) {
                window.alert("Thiếu thông tin scope gallery");
                return;
            }
            apiRequest(scopedUrl("/api/galleries/" + id, galleryScope), {
                method: "PATCH",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ data: { stt: value } })
            }).catch(function (error) { window.alert(error.message); });
            return;
        }
        var payload = { resource: resource, id: id, value: value };
        if (isTypeScopedInlineResource(resource)) payload.type = resolveInlineType(page, resource);
        apiRequest("/api/admin/stt", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload)
        }).catch(function (error) { window.alert(error.message); });
    }, true);

    document.addEventListener("click", function (event) {
        var link = event.target.closest && event.target.closest(".copy-now");
        if (!link) return;
        var resource = String(link.dataset.table || "");
        if (!["product", "news"].includes(resource)) return;
        event.preventDefault();
        event.stopImmediatePropagation();
        var id = Number(link.dataset.id || "0");
        var type = new URL(window.location.href).searchParams.get("type") || "";
        if (!id || !type) return window.alert("Thiếu loại nội dung cần sao chép");
        var copyImage = /^(1|true)$/i.test(String(link.dataset.copyimg || ""));
        if (typeof window.holdonOpen === "function") window.holdonOpen("sk-rect", "Đang sao chép...", "rgba(0,0,0,0.8)", "white");
        apiRequest("/api/content/" + resource + "/" + id + "/copy?type=" + encodeURIComponent(type) + "&copy_image=" + String(copyImage), { method: "POST" })
            .then(function () { window.location.reload(); })
            .catch(function (error) { window.alert(error.message); })
            .finally(function () { if (typeof window.holdonClose === "function") window.holdonClose(); });
    }, true);

    document.addEventListener("submit", function (event) {
        var form = event.target;
        if (!(form instanceof HTMLFormElement) || !form.action) return;
        var actionUrl;
        try { actionUrl = new URL(form.action, window.location.href); } catch (_) { return; }
        if (actionUrl.searchParams.get("act") !== "save_photo") return;
        var component = actionUrl.searchParams.get("com") || "";
        if (component !== "photo" && component !== "product" && component !== "news") return;
        event.preventDefault();
        if (typeof window.holdonOpen === "function") window.holdonOpen("sk-rect", "Đang lưu gallery...", "rgba(0,0,0,0.8)", "white");
        var save = component === "photo" ? savePhotoManagerForm(form, actionUrl) : saveGalleryForm(form, actionUrl);
        save.catch(function (error) { window.alert(error.message); })
            .finally(function () { if (typeof window.holdonClose === "function") window.holdonClose(); });
    });

    document.addEventListener("submit", function (event) {
        var form = event.target;
        if (!(form instanceof HTMLFormElement) || !form.action) return;
        var actionUrl;
        try { actionUrl = new URL(form.action, window.location.href); } catch (_) { return; }
        var action = actionUrl.searchParams.get("act") || "";
        var component = (actionUrl.searchParams.get("com") || "").toLowerCase();
        if (!["product", "news", "static", "seopage", "setting", "order", "places", "pushonesignal", "user"].includes(component)) return;
        if (!(action === "save" || action === "save_copy" || action === "save_admin" || action === "save_permission_group" || action === "admin_edit" || /^save_(cat|list|item|sub|brand|size|doday|mau|city|district|wards|street)$/.test(action))) return;
        event.preventDefault();
        if (typeof window.holdonOpen === "function") window.holdonOpen("sk-rect", "Đang lưu dữ liệu...", "rgba(0,0,0,0.8)", "white");
        saveAdminForm(form, actionUrl, event.submitter).then(function (handled) {
            if (!handled) form.submit();
        }).catch(function (error) { window.alert(error.message); })
            .finally(function () { if (typeof window.holdonClose === "function") window.holdonClose(); });
    });

    var phpPushOneSignal = window.pushOneSignal;
    function runLegacyPushOneSignal(value) {
        if (typeof phpPushOneSignal === "function") return phpPushOneSignal(value);
        return window.alert("OneSignal chưa được kết nối với FastAPI.");
    }
    window.pushOneSignal = function (value) {
        var url;
        try { url = new URL(value, window.location.href); } catch (_) { return runLegacyPushOneSignal(value); }
        if ((url.searchParams.get("com") || "").toLowerCase() !== "pushonesignal" || url.searchParams.get("act") !== "sync") return runLegacyPushOneSignal(value);
        var id = Number(url.searchParams.get("id") || "0");
        if (!id) return window.alert("Thiếu thông báo cần gửi");
        if (typeof window.holdonOpen === "function") window.holdonOpen("sk-rect", "Đang gửi thông báo...", "rgba(0,0,0,0.8)", "white");
        apiRequest("/api/admin/onesignal/" + id + "/send", { method: "POST" })
            .then(function () { window.alert("OneSignal đã nhận thông báo."); })
            .catch(function (error) { window.alert(error.message); })
            .finally(function () { if (typeof window.holdonClose === "function") window.holdonClose(); });
    };

})();
