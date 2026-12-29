import React, { useEffect, useRef, useState } from "react";
import { apiFetch } from "../lib/api";
import { useApp } from "../context/AppContext";
import { Modal } from "./UiKit";
import {
  Bold,
  Italic,
  Heading2,
  Heading3,
  List,
  ListOrdered,
  Link as LinkIcon,
  Code,
  Sparkles,
  Loader2,
  Quote,
} from "lucide-react";

export function RichTextEditor({
  label,
  value,
  onChange,
  placeholder = "Nhập nội dung chi tiết...",
  minHeight = "260px",
  aiContextKeyword = "",
  defaultKeyword = "",
  aiSection = "noidung",
  aiDefaultOperation = "article",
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
}) {
  const effectiveKeyword = aiContextKeyword || defaultKeyword;
  const { toast, config } = useApp();
  const editorRef = useRef<HTMLDivElement | null>(null);
  const [sourceMode, setSourceMode] = useState(false);
  const [aiOpen, setAiOpen] = useState(false);
  const [aiKeyword, setAiKeyword] = useState(effectiveKeyword);
  const [aiOp, setAiOp] = useState<string>(aiDefaultOperation);
  const [aiStyle, setAiStyle] = useState("chuyên nghiệp, rõ ràng, chuẩn giáo dục số TITKUL");
  const [aiLength, setAiLength] = useState(600);
  const [aiLoading, setAiLoading] = useState(false);
  const [aiPreview, setAiPreview] = useState("");

  useEffect(() => {
    if (effectiveKeyword && !aiKeyword) {
      setAiKeyword(effectiveKeyword);
    }
  }, [effectiveKeyword, aiKeyword]);

  useEffect(() => {
    if (!sourceMode && editorRef.current && editorRef.current.innerHTML !== (value || "")) {
      editorRef.current.innerHTML = value || "";
    }
  }, [value, sourceMode]);

  const exec = (cmd: string, arg?: string) => {
    if (sourceMode) return;
    editorRef.current?.focus();
    document.execCommand(cmd, false, arg);
    if (editorRef.current) {
      onChange(editorRef.current.innerHTML);
    }
  };

  const insertLink = () => {
    const url = window.prompt("Nhập đường dẫn liên kết (https://...):", "https://");
    if (url && /^https?:\/\//i.test(url.trim())) {
      exec("createLink", url.trim());
    }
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
      setAiPreview(res.text || "");
      toast.success("AI đã tạo gợi ý nội dung");
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Không gọi được AI");
    } finally {
      setAiLoading(false);
    }
  };

  return (
    <div className="space-y-2">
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
            onClick={() => setSourceMode((s) => !s)}
            className={`inline-flex items-center gap-1 rounded-lg border px-2.5 py-1 text-xs font-semibold ${
              sourceMode
                ? "border-slate-800 bg-slate-900 text-white"
                : "border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
            }`}
          >
            <Code className="w-3.5 h-3.5" />
            {sourceMode ? "Chế độ Trực quan" : "Mã HTML"}
          </button>
        </div>
      </div>

      <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-2xs focus-within:border-[#1267CC] focus-within:ring-2 focus-within:ring-[#1267CC]/15">
        {!sourceMode && (
          <div className="flex flex-wrap items-center gap-1 border-b border-slate-100 bg-slate-50/80 px-2.5 py-1.5">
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
            <span className="mx-1 h-4 w-px bg-slate-200" />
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
              onClick={insertLink}
              title="Chèn liên kết"
              className="rounded-md p-1.5 text-slate-700 hover:bg-slate-200/70"
            >
              <LinkIcon className="w-4 h-4" />
            </button>
          </div>
        )}

        {sourceMode ? (
          <textarea
            value={value}
            onChange={(e) => onChange(e.target.value)}
            placeholder={placeholder}
            style={{ minHeight }}
            className="w-full p-4 font-mono text-xs text-slate-800 focus:outline-none resize-y"
          />
        ) : (
          <div
            ref={editorRef}
            contentEditable
            suppressContentEditableWarning
            onInput={(e) => onChange((e.currentTarget as HTMLDivElement).innerHTML)}
            style={{ minHeight }}
            data-placeholder={placeholder}
            className="prose prose-sm max-w-none p-4 text-slate-800 focus:outline-none [&_h2]:text-lg [&_h2]:font-bold [&_h2]:mt-3 [&_h3]:text-base [&_h3]:font-semibold [&_ul]:list-disc [&_ul]:pl-5 [&_ol]:list-decimal [&_ol]:pl-5 [&_a]:text-[#1267CC] [&_a]:underline [&_blockquote]:border-l-4 [&_blockquote]:border-blue-300 [&_blockquote]:pl-3 [&_blockquote]:italic"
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
                className="max-h-60 overflow-y-auto rounded-lg border border-slate-200 bg-white p-3 text-sm text-slate-800"
                dangerouslySetInnerHTML={{ __html: aiPreview }}
              />
              <div className="flex items-center justify-end gap-2">
                <button
                  type="button"
                  onClick={() => {
                    onChange((value ? `${value}\n` : "") + aiPreview);
                    setAiOpen(false);
                    toast.success("Đã chèn nối tiếp vào khung soạn thảo");
                  }}
                  className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                >
                  Chèn nối tiếp
                </button>
                <button
                  type="button"
                  onClick={() => {
                    onChange(aiPreview);
                    setAiOpen(false);
                    toast.success("Đã áp dụng nội dung vào khung soạn thảo");
                  }}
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
