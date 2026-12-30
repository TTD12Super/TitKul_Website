import React, { useEffect, useMemo, useRef, useState } from "react";
import { apiFetch } from "../lib/api";
import {
  decodeLegacyEntityHtml,
  normalizeCkeHtml,
  plainTextToCkeHtml,
} from "../lib/richHtml";
import { useApp } from "../context/AppContext";
import { Modal } from "./UiKit";
import {
  AlignCenter,
  AlignLeft,
  AlignRight,
  Bold,
  Code,
  Eraser,
  Heading1,
  Heading2,
  Heading3,
  ImagePlus,
  Italic,
  Link as LinkIcon,
  List,
  ListOrdered,
  Loader2,
  Maximize2,
  Minimize2,
  Minus,
  Pilcrow,
  Quote,
  Sparkles,
  Underline,
} from "lucide-react";

export function RichTextEditor({
  label,
  value,
  onChange,
  placeholder = "Nhập nội dung chi tiết...",
  minHeight = "480px",
  aiContextKeyword = "",
  defaultKeyword = "",
  aiSection = "noidung",
  aiDefaultOperation = "article",
  bucket = "news",
}: {
  label: string;
  value: string;
  onChange: (html: string) => void;
  placeholder?: string;
  minHeight?: string;
  aiContextKeyword?: string;
  defaultKeyword?: string;
  aiSection?: "mota" | "noidung";
  aiDefaultOperation?: "article" | "product" | "description";
  bucket?: string;
}) {
  const effectiveKeyword = aiContextKeyword || defaultKeyword;
  const { toast, config } = useApp();
  const editorRef = useRef<HTMLDivElement | null>(null);
  const imageInputRef = useRef<HTMLInputElement | null>(null);
  const lastEmittedRef = useRef<string>("");
  const isComposingRef = useRef<boolean>(false);

  const [sourceMode, setSourceMode] = useState(false);
  const [maximized, setMaximized] = useState(false);
  const [sourceText, setSourceText] = useState("");
  const [uploadingImage, setUploadingImage] = useState(false);
  const [aiOpen, setAiOpen] = useState(false);
  const [aiKeyword, setAiKeyword] = useState(effectiveKeyword);
  const [aiOp, setAiOp] = useState<string>(aiDefaultOperation);
  const [aiStyle, setAiStyle] = useState("chuyên nghiệp, rõ ràng, chuẩn giáo dục số TITKUL");
  const [aiLength, setAiLength] = useState(600);
  const [aiLoading, setAiLoading] = useState(false);
  const [aiPreview, setAiPreview] = useState("");

  const decodedValue = useMemo(() => decodeLegacyEntityHtml(value || ""), [value]);

  useEffect(() => {
    if (effectiveKeyword && !aiKeyword) {
      setAiKeyword(effectiveKeyword);
    }
  }, [effectiveKeyword, aiKeyword]);

  useEffect(() => {
    if (sourceMode) return;
    const el = editorRef.current;
    if (!el || isComposingRef.current) return;
    if (decodedValue === lastEmittedRef.current && el.innerHTML !== "") return;
    const normalized = decodedValue ? normalizeCkeHtml(decodedValue) : "";
    if (el.innerHTML !== normalized) {
      el.innerHTML = normalized;
    }
    lastEmittedRef.current = decodedValue;
  }, [decodedValue, sourceMode]);

  const ensureParagraphSeparator = () => {
    try {
      document.execCommand("defaultParagraphSeparator", false, "p");
    } catch {
      /* Browser may not support defaultParagraphSeparator */
    }
  };

  const emitFromDom = () => {
    const el = editorRef.current;
    if (!el) return;
    const normalized = normalizeCkeHtml(el.innerHTML);
    lastEmittedRef.current = normalized;
    onChange(normalized);
  };

  const exec = (cmd: string, arg?: string) => {
    if (sourceMode) return;
    const el = editorRef.current;
    if (!el) return;
    el.focus();
    ensureParagraphSeparator();
    document.execCommand(cmd, false, arg);
    emitFromDom();
  };

  const toggleSourceMode = () => {
    if (!sourceMode) {
      const formatted = normalizeCkeHtml(editorRef.current ? editorRef.current.innerHTML : decodedValue);
      setSourceText(formatted);
      lastEmittedRef.current = formatted;
      if (formatted !== value) onChange(formatted);
      setSourceMode(true);
    } else {
      const normalized = normalizeCkeHtml(sourceText);
      lastEmittedRef.current = normalized;
      onChange(normalized);
      setSourceMode(false);
    }
  };

  const handlePaste = (e: React.ClipboardEvent<HTMLDivElement>) => {
    const htmlData = e.clipboardData?.getData("text/html") || "";
    const textData = e.clipboardData?.getData("text/plain") || "";
    if (!htmlData.trim() && !textData) return;

    e.preventDefault();
    ensureParagraphSeparator();
    const fragment = htmlData.trim()
      ? normalizeCkeHtml(htmlData)
      : plainTextToCkeHtml(textData);
    if (fragment) {
      document.execCommand("insertHTML", false, fragment);
      emitFromDom();
    }
  };

  const handleBlur = () => {
    if (isComposingRef.current || !editorRef.current) return;
    const normalized = normalizeCkeHtml(editorRef.current.innerHTML);
    if (editorRef.current.innerHTML !== normalized) {
      editorRef.current.innerHTML = normalized;
    }
    if (normalized !== lastEmittedRef.current) {
      lastEmittedRef.current = normalized;
      onChange(normalized);
    }
  };

  const insertLink = () => {
    const url = window.prompt("Nhập đường dẫn liên kết (https://...):", "https://");
    if (url && /^(https?:\/\/|mailto:|tel:|\/|#)/i.test(url.trim())) {
      exec("createLink", url.trim());
    }
  };

  const handleUploadInlineImage = async (file: File) => {
    setUploadingImage(true);
    try {
      const form = new FormData();
      form.append("bucket", bucket);
      form.append("file", file);
      const res = await apiFetch<{ filename: string }>("/api/media/upload", {
        method: "POST",
        body: form,
      });
      const imgUrl = `/upload/${encodeURIComponent(bucket)}/${encodeURIComponent(res.filename)}`;
      const imgHtml = `<p><img src="${imgUrl}" alt="${res.filename.replace(/"/g, "")}"></p>`;
      if (sourceMode) {
        const next = (sourceText ? `${sourceText}\n\n` : "") + imgHtml;
        setSourceText(next);
        onChange(normalizeCkeHtml(next));
      } else if (editorRef.current) {
        editorRef.current.focus();
        document.execCommand("insertHTML", false, imgHtml);
        emitFromDom();
      }
      toast.success("Đã chèn ảnh vào nội dung bài viết");
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Không tải được ảnh lên");
    } finally {
      setUploadingImage(false);
      if (imageInputRef.current) imageInputRef.current.value = "";
    }
  };

  const applyAiContent = (mode: "append" | "replace") => {
    const cleanAi = normalizeCkeHtml(aiPreview);
    const currentClean = normalizeCkeHtml(sourceMode ? sourceText : decodedValue);
    const next =
      mode === "append" && currentClean ? `${currentClean}\n\n${cleanAi}` : cleanAi;
    lastEmittedRef.current = "";
    if (sourceMode) setSourceText(next);
    onChange(next);
    setAiOpen(false);
    toast.success(
      mode === "append"
        ? "Đã chèn nối tiếp vào khung soạn thảo"
        : "Đã áp dụng nội dung vào khung soạn thảo"
    );
  };

  const runAiGenerate = async () => {
    if (!aiKeyword.trim()) {
      toast.error("Vui lòng nhập chủ đề hoặc từ khóa cần viết");
      return;
    }
    setAiLoading(true);
    try {
      const res = await apiFetch<{ text: string }>("/api/ai/generate", {
        method: "POST",
        json: {
          operation: aiOp,
          keyword: aiKeyword.trim(),
          language: "vi",
          style: aiStyle.trim() || "thân thiện, rõ ràng",
          length: aiLength,
          section: aiSection,
        },
      });
      setAiPreview(normalizeCkeHtml(res.text || ""));
      toast.success("AI đã tạo gợi ý nội dung");
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Không gọi được AI");
    } finally {
      setAiLoading(false);
    }
  };

  const effectiveMinHeight = maximized ? "calc(100vh - 140px)" : minHeight;

  return (
    <div
      className={
        maximized
          ? "fixed inset-0 z-50 bg-white p-4 sm:p-6 overflow-y-auto space-y-3"
          : "space-y-2"
      }
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <label className="block text-sm font-semibold text-slate-800">{label}</label>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => {
              if (!aiKeyword && effectiveKeyword) setAiKeyword(effectiveKeyword);
              setAiOpen(true);
            }}
            className="inline-flex items-center gap-1.5 rounded-lg border border-blue-200 bg-blue-50 px-2.5 py-1 text-xs font-semibold text-[#1267CC] hover:bg-blue-100"
          >
            <Sparkles className="w-3.5 h-3.5" />
            Trợ lý AI soạn bài
          </button>
          <button
            type="button"
            onClick={toggleSourceMode}
            className={`inline-flex items-center gap-1 rounded-lg border px-2.5 py-1 text-xs font-semibold ${
              sourceMode
                ? "border-slate-800 bg-slate-900 text-white"
                : "border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
            }`}
          >
            <Code className="w-3.5 h-3.5" />
            {sourceMode ? "Chế độ Trực quan" : "Mã HTML"}
          </button>
          <button
            type="button"
            onClick={() => setMaximized((m) => !m)}
            title={maximized ? "Thu nhỏ về trang" : "Phóng to khung soạn thảo"}
            className={`inline-flex items-center gap-1 rounded-lg border px-2.5 py-1 text-xs font-semibold ${
              maximized
                ? "border-[#1267CC] bg-[#1267CC] text-white"
                : "border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
            }`}
          >
            {maximized ? <Minimize2 className="w-3.5 h-3.5" /> : <Maximize2 className="w-3.5 h-3.5" />}
            {maximized ? "Thu nhỏ" : "Mở rộng"}
          </button>
        </div>
      </div>

      <input
        ref={imageInputRef}
        type="file"
        accept="image/jpeg,image/png,image/webp,image/gif"
        className="hidden"
        onChange={(e) => {
          const f = e.target.files?.[0];
          if (f) void handleUploadInlineImage(f);
        }}
      />

      <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-2xs focus-within:border-[#1267CC] focus-within:ring-2 focus-within:ring-[#1267CC]/15">
        {!sourceMode && (
          <div className="flex flex-wrap items-center gap-1 border-b border-slate-100 bg-slate-50/80 px-2.5 py-1.5">
            <button
              type="button"
              onClick={() => exec("formatBlock", "P")}
              title="Đoạn văn (<p>)"
              className="rounded-md p-1.5 text-slate-700 hover:bg-slate-200/70"
            >
              <Pilcrow className="w-4 h-4" />
            </button>
            <button
              type="button"
              onClick={() => exec("formatBlock", "H1")}
              title="Tiêu đề lớn H1"
              className="rounded-md p-1.5 text-slate-700 hover:bg-slate-200/70"
            >
              <Heading1 className="w-4 h-4" />
            </button>
            <button
              type="button"
              onClick={() => exec("formatBlock", "H2")}
              title="Tiêu đề H2"
              className="rounded-md p-1.5 text-slate-700 hover:bg-slate-200/70"
            >
              <Heading2 className="w-4 h-4" />
            </button>
            <button
              type="button"
              onClick={() => exec("formatBlock", "H3")}
              title="Tiêu đề H3"
              className="rounded-md p-1.5 text-slate-700 hover:bg-slate-200/70"
            >
              <Heading3 className="w-4 h-4" />
            </button>
            <button
              type="button"
              onClick={() => exec("formatBlock", "BLOCKQUOTE")}
              title="Trích dẫn"
              className="rounded-md p-1.5 text-slate-700 hover:bg-slate-200/70"
            >
              <Quote className="w-4 h-4" />
            </button>
            <span className="mx-1 h-4 w-px bg-slate-200" />
            <button
              type="button"
              onClick={() => exec("bold")}
              title="In đậm"
              className="rounded-md p-1.5 text-slate-700 hover:bg-slate-200/70"
            >
              <Bold className="w-4 h-4" />
            </button>
            <button
              type="button"
              onClick={() => exec("italic")}
              title="In nghiêng"
              className="rounded-md p-1.5 text-slate-700 hover:bg-slate-200/70"
            >
              <Italic className="w-4 h-4" />
            </button>
            <button
              type="button"
              onClick={() => exec("underline")}
              title="Gạch chân"
              className="rounded-md p-1.5 text-slate-700 hover:bg-slate-200/70"
            >
              <Underline className="w-4 h-4" />
            </button>
            <button
              type="button"
              onClick={() => exec("removeFormat")}
              title="Xóa định dạng chữ"
              className="rounded-md p-1.5 text-slate-700 hover:bg-slate-200/70"
            >
              <Eraser className="w-4 h-4" />
            </button>
            <span className="mx-1 h-4 w-px bg-slate-200" />
            <button
              type="button"
              onClick={() => exec("justifyLeft")}
              title="Căn trái"
              className="rounded-md p-1.5 text-slate-700 hover:bg-slate-200/70"
            >
              <AlignLeft className="w-4 h-4" />
            </button>
            <button
              type="button"
              onClick={() => exec("justifyCenter")}
              title="Căn giữa"
              className="rounded-md p-1.5 text-slate-700 hover:bg-slate-200/70"
            >
              <AlignCenter className="w-4 h-4" />
            </button>
            <button
              type="button"
              onClick={() => exec("justifyRight")}
              title="Căn phải"
              className="rounded-md p-1.5 text-slate-700 hover:bg-slate-200/70"
            >
              <AlignRight className="w-4 h-4" />
            </button>
            <span className="mx-1 h-4 w-px bg-slate-200" />
            <button
              type="button"
              onClick={() => exec("insertUnorderedList")}
              title="Danh sách chấm"
              className="rounded-md p-1.5 text-slate-700 hover:bg-slate-200/70"
            >
              <List className="w-4 h-4" />
            </button>
            <button
              type="button"
              onClick={() => exec("insertOrderedList")}
              title="Danh sách số"
              className="rounded-md p-1.5 text-slate-700 hover:bg-slate-200/70"
            >
              <ListOrdered className="w-4 h-4" />
            </button>
            <button
              type="button"
              onClick={() => exec("insertHorizontalRule")}
              title="Đường kẻ ngang (<hr>)"
              className="rounded-md p-1.5 text-slate-700 hover:bg-slate-200/70"
            >
              <Minus className="w-4 h-4" />
            </button>
            <button
              type="button"
              onClick={insertLink}
              title="Chèn liên kết"
              className="rounded-md p-1.5 text-slate-700 hover:bg-slate-200/70"
            >
              <LinkIcon className="w-4 h-4" />
            </button>
            <button
              type="button"
              disabled={uploadingImage}
              onClick={() => imageInputRef.current?.click()}
              title="Chèn ảnh vào bài viết"
              className="rounded-md p-1.5 text-slate-700 hover:bg-slate-200/70 disabled:opacity-50"
            >
              {uploadingImage ? (
                <Loader2 className="w-4 h-4 animate-spin text-[#1267CC]" />
              ) : (
                <ImagePlus className="w-4 h-4" />
              )}
            </button>
          </div>
        )}

        {sourceMode ? (
          <textarea
            value={sourceText}
            onChange={(e) => {
              const next = e.target.value;
              setSourceText(next);
              onChange(next);
            }}
            onBlur={() => {
              const normalized = normalizeCkeHtml(sourceText);
              setSourceText(normalized);
              lastEmittedRef.current = normalized;
              onChange(normalized);
            }}
            placeholder={placeholder}
            style={{ minHeight: effectiveMinHeight }}
            className="w-full p-5 font-mono text-xs leading-relaxed text-slate-800 focus:outline-none resize-y"
          />
        ) : (
          <div
            ref={editorRef}
            contentEditable
            suppressContentEditableWarning
            onFocus={ensureParagraphSeparator}
            onCompositionStart={() => {
              isComposingRef.current = true;
            }}
            onCompositionEnd={() => {
              isComposingRef.current = false;
              emitFromDom();
            }}
            onInput={() => {
              if (!isComposingRef.current) {
                emitFromDom();
              }
            }}
            onPaste={handlePaste}
            onBlur={handleBlur}
            style={{ minHeight: effectiveMinHeight }}
            data-placeholder={placeholder}
            className="prose prose-sm max-w-none p-5 text-[15px] leading-relaxed text-slate-800 focus:outline-none resize-y overflow-y-auto [&_p]:my-2.5 [&_p:first-child]:mt-0 [&_article]:space-y-2.5 [&_section]:space-y-2.5 [&_h1]:text-xl [&_h1]:font-extrabold [&_h1]:mt-3 [&_h2]:text-lg [&_h2]:font-bold [&_h2]:mt-3 [&_h3]:text-base [&_h3]:font-semibold [&_ul]:list-disc [&_ul]:pl-5 [&_ol]:list-decimal [&_ol]:pl-5 [&_a]:text-[#1267CC] [&_a]:underline [&_blockquote]:border-l-4 [&_blockquote]:border-blue-300 [&_blockquote]:pl-3 [&_blockquote]:italic [&_img]:max-w-full [&_img]:h-auto [&_img]:rounded-xl"
          />
        )}
      </div>

      <Modal
        open={aiOpen}
        onClose={() => setAiOpen(false)}
        title="Trợ lý AI soạn thảo nội dung chuẩn SEO"
        subtitle={
          config?.runtime_flags.ai_configured
            ? "Sử dụng cấu hình nhà cung cấp AI đã thiết lập trong hệ thống."
            : "Lưu ý: Chưa cấu hình API Key AI trong mục Thiết lập hệ thống > Cấu hình AI."
        }
      >
        <div className="space-y-4">
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">
              Chủ đề / Từ khóa trọng tâm
            </label>
            <input
              type="text"
              value={aiKeyword}
              onChange={(e) => setAiKeyword(e.target.value)}
              placeholder="Ví dụ: Giải pháp chuyển đổi số trường học thông minh HDSchool"
              className="w-full rounded-xl border border-slate-300 px-3.5 py-2 text-sm focus:border-[#1267CC] focus:outline-none"
            />
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Chế độ viết</label>
              <select
                value={aiOp}
                onChange={(e) => setAiOp(e.target.value)}
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm bg-white"
              >
                <option value="article">Bài viết SEO (HTML)</option>
                <option value="product">Giới thiệu sản phẩm</option>
                <option value="description">Tóm tắt ngắn (2 câu)</option>
                <option value="title">Tiêu đề chuẩn SEO</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Độ dài (~từ)</label>
              <input
                type="number"
                min={100}
                max={3000}
                step={100}
                value={aiLength}
                onChange={(e) => setAiLength(Number(e.target.value) || 600)}
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Giọng văn</label>
              <input
                type="text"
                value={aiStyle}
                onChange={(e) => setAiStyle(e.target.value)}
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
          </div>

          <button
            type="button"
            disabled={aiLoading}
            onClick={() => void runAiGenerate()}
            className="inline-flex items-center gap-2 rounded-xl bg-[#1267CC] px-4 py-2 text-sm font-semibold text-white hover:bg-blue-700 disabled:opacity-50"
          >
            {aiLoading ? <Loader2 className="w-4 h-4 animate-spin" /> : <Sparkles className="w-4 h-4" />}
            {aiLoading ? "AI đang biên soạn..." : "Tạo bản nháp gợi ý"}
          </button>

          {aiPreview && (
            <div className="space-y-3 rounded-xl border border-blue-200 bg-blue-50/40 p-4">
              <p className="text-xs font-semibold text-slate-600">
                Xem trước nội dung AI đề xuất (chỉ áp dụng khi bạn bấm duyệt):
              </p>
              <div
                className="max-h-60 overflow-y-auto rounded-lg border border-slate-200 bg-white p-3 text-sm text-slate-800 [&_p]:my-2"
                dangerouslySetInnerHTML={{ __html: aiPreview }}
              />
              <div className="flex items-center justify-end gap-2">
                <button
                  type="button"
                  onClick={() => applyAiContent("append")}
                  className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                >
                  Chèn nối tiếp
                </button>
                <button
                  type="button"
                  onClick={() => applyAiContent("replace")}
                  className="rounded-lg bg-[#1267CC] px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-blue-700"
                >
                  Thay thế nội dung hiện tại
                </button>
              </div>
            </div>
          )}
        </div>
      </Modal>
    </div>
  );
}
