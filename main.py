import sys
import os
import io
import threading

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import gradio as gr
import config
from src.llm_engine import LLMEngine
from src.knowledge_base import KnowledgeBase
from src.document_generator import DocumentGenerator
from src.presentation_generator import PresentationGenerator

llm: LLMEngine = None
kb: KnowledgeBase = None
doc_gen = DocumentGenerator()
pres_gen = PresentationGenerator()

CSS = ".gradio-container{max-width:1200px!important}.main-title{text-align:center;background:linear-gradient(135deg,#667eea 0%,#764ba2 100%);-webkit-background-clip:text;-webkit-text-fill-color:transparent;font-size:2.5em!important;font-weight:bold;margin-bottom:0.2em}.subtitle{text-align:center;color:#666;font-size:1.1em;margin-bottom:1em}"

def init_kb():
    global kb
    if kb is None: kb = KnowledgeBase()
    return kb

def init_llm():
    global llm
    if llm is None:
        llm = LLMEngine()
        llm.load()
    return llm

def on_index_books():
    try:
        k = init_kb()
        r = k.index_all_books()
        s = k.stats()
        res = f"{r}\n\n📊 Статистика:\n  Книг: {s['total_books']}\n  Фрагментов: {s['total_chunks']}"
        if s['books']: res += "\n  Книги: " + ", ".join(s['books'])
        return res
    except Exception as e: return f"❌ Ошибка: {e}"

def on_add_book(files):
    if not files: return "Выберите файлы"
    try:
        k = init_kb()
        res = []
        for f in files:
            name = os.path.basename(f.name if hasattr(f, 'name') else f)
            dest = os.path.join(config.BOOKS_DIR, name)
            import shutil
            shutil.copy2(f.name if hasattr(f, 'name') else f, dest)
            res.append(k.add_book(dest))
        s = k.stats()
        return "\n".join(res) + f"\n\n📊 Всего: {s['total_books']} книг, {s['total_chunks']} фрагментов"
    except Exception as e: return f"❌ Ошибка: {e}"

def on_clear_kb():
    try: return init_kb().clear()
    except Exception as e: return f"❌ Ошибка: {e}"

def on_get_stats():
    try:
        s = init_kb().stats()
        t = f"📚 Книг: {s['total_books']}\n📄 Фрагментов: {s['total_chunks']}"
        if s['books']: t += "\n\n📖 Книги:\n" + "\n".join(f"  • {b}" for b in s['books'])
        else: t += "\n\n⚠️ Книги не добавлены."
        return t
    except Exception as e: return f"❌ Ошибка: {e}"

def generate_document(topic, doc_type, fmt):
    if not topic.strip(): return "Введите тему", None
    try:
        k, l = init_kb(), init_llm()
        t_map = {"Отчёт":"report","Конспект":"summary","Эссе":"essay","Анализ":"analysis","Подготовка к экзамену":"exam_prep"}
        ctx = k.search(topic)
        text = l.generate_with_context(config.PROMPTS[t_map.get(doc_type, "report")], topic, ctx)
        out = {"Оба (DOCX + MD)":"both","DOCX":"docx","Markdown":"md"}.get(fmt, "both")
        ru = {"Отчёт":"отчёт","Конспект":"конспект","Эссе":"эссе","Анализ":"анализ","Подготовка к экзамену":"экзамен"}.get(doc_type, "документ")
        files = doc_gen.generate(text, topic, ru, out)
        return text, "✅ Сохранено:\n" + "\n".join(f"📁 {os.path.basename(f)}" for f in files) + f"\n\nПапка: {config.OUTPUT_DIR}"
    except FileNotFoundError: return "❌ Модель не найдена", None
    except Exception as e: return f"❌ Ошибка: {e}", f"❌ {e}"

def generate_presentation(topic):
    if not topic.strip(): return "Введите тему", None
    try:
        k, l = init_kb(), init_llm()
        ctx = k.search(topic)
        text = l.generate_with_context(config.PROMPTS["presentation"], topic, ctx)
        fp = pres_gen.generate(text, topic)
        return text, f"✅ Презентация сохранена:\n📁 {os.path.basename(fp)}\n\nПапка: {config.OUTPUT_DIR}"
    except FileNotFoundError: return "❌ Модель не найдена", None
    except Exception as e: return f"❌ Ошибка: {e}", f"❌ {e}"

def chat_respond(message, history):
    if not message.strip(): return "", history
    try:
        k, l = init_kb(), init_llm()
        ctx = k.search(message)
        response = ""
        for token in l.generate_with_context(config.PROMPTS["qa"], message, ctx, stream=True):
            response += token
            yield history + [[message, response]]
    except FileNotFoundError:
        yield history + [[message, "❌ Модель не найдена."]]
    except Exception as e:
        yield history + [[message, f"❌ Ошибка: {e}"]]

def get_model_info():
    exists = os.path.exists(config.LLM_MODEL_PATH)
    size = f" ({os.path.getsize(config.LLM_MODEL_PATH)/(1024**3):.1f} GB)" if exists else ""
    status = "✅ Найдена" if exists else "❌ Не найдена"
    return (f"## Состояние системы\n\n"
            f"### LLM Модель\n- **Путь**: `{config.LLM_MODEL_PATH}`\n- **Статус**: {status}{size}\n"
            f"- **Контекст**: {config.LLM_CONTEXT_SIZE} | **GPU слои**: {config.LLM_GPU_LAYERS}\n\n"
            f"### Эмбеддинги & Реранкер\n- **Embeddings**: `{config.EMBEDDING_MODEL}`\n"
            f"- **Reranker**: `{config.RERANKER_MODEL}` ({'✅' if config.USE_RERANKER else '❌'})\n\n"
            f"### Директории\n- 📚 `{config.BOOKS_DIR}`\n- 📁 `{config.OUTPUT_DIR}`\n- 🤖 `{config.MODELS_DIR}`\n\n"
            f"💡 Скачать модель:\n```powershell\n"
            f"hf download bartowski/Qwen2.5-7B-Instruct-GGUF \"Qwen2.5-7B-Instruct-Q4_K_M.gguf\" --local-dir models \n"
            f"Rename-Item models\\Qwen2.5-7B-Instruct-Q4_K_M.gguf models\\model.gguf\n```")

def list_output_files():
    if not os.path.exists(config.OUTPUT_DIR): return "Пока нет созданных документов"
    files = []
    for f in sorted(os.listdir(config.OUTPUT_DIR), reverse=True):
        sz = os.path.getsize(os.path.join(config.OUTPUT_DIR, f))
        files.append(f"📄 {f} ({sz/1024:.1f} KB)" if sz < 1024**2 else f"📄 {f} ({sz/(1024**2):.1f} MB)")
    return "\n".join(files) if files else "Пока нет созданных документов"

def create_gui():
    with gr.Blocks(title="Study AI Assistant") as app:
        gr.HTML('<div style="text-align:center;padding:20px 0"><h1 class="main-title">📚 Study AI Assistant</h1><p class="subtitle">Локальный ИИ-ассистент для учёбы — учится по вашим книгам</p></div>')
        with gr.Tabs():
            with gr.TabItem("💬 Чат", id="chat"):
                gr.Markdown("### Задайте вопрос по вашим книгам")
                chatbot = gr.Chatbot(height=500, show_label=False, avatar_images=(None, "https://em-content.zobj.net/source/twitter/376/robot_1f916.png"))
                with gr.Row():
                    inp = gr.Textbox(placeholder="Введите вопрос...", show_label=False, scale=9, container=False)
                    btn = gr.Button("Отправить", variant="primary", scale=1)
                clr = gr.Button("🗑️ Очистить чат", size="sm")
                btn.click(chat_respond, [inp, chatbot], chatbot).then(lambda: "", outputs=[inp])
                inp.submit(chat_respond, [inp, chatbot], chatbot).then(lambda: "", outputs=[inp])
                clr.click(lambda: [], outputs=[chatbot])

            with gr.TabItem("📝 Документы", id="docs"):
                gr.Markdown("### Создание учебных документов")
                with gr.Row():
                    topic = gr.Textbox(label="Тема", placeholder="Введите тему...", scale=3)
                    dtype = gr.Dropdown(choices=["Отчёт","Конспект","Эссе","Анализ","Подготовка к экзамену"], value="Отчёт", label="Тип", scale=1)
                    fmt = gr.Dropdown(choices=["Оба (DOCX + MD)","DOCX","Markdown"], value="Оба (DOCX + MD)", label="Формат", scale=1)
                gen = gr.Button("🚀 Создать документ", variant="primary", size="lg")
                out = gr.Textbox(label="Сгенерированный текст", lines=20)
                st = gr.Textbox(label="Статус", lines=3)
                gen.click(generate_document, [topic, dtype, fmt], [out, st])

            with gr.TabItem("📊 Презентации", id="pres"):
                gr.Markdown("### Создание презентаций PowerPoint")
                ptopic = gr.Textbox(label="Тема презентации", placeholder="Введите тему...")
                pgen = gr.Button("🚀 Создать презентацию", variant="primary", size="lg")
                pout = gr.Textbox(label="Структура презентации", lines=20)
                pst = gr.Textbox(label="Статус", lines=3)
                pgen.click(generate_presentation, [ptopic], [pout, pst])

            with gr.TabItem("📖 Книги", id="books"):
                gr.Markdown("### Управление базой знаний")
                with gr.Row():
                    with gr.Column(scale=1):
                        gr.Markdown("#### Загрузить книги")
                        upl = gr.File(label="Выберите файлы", file_count="multiple", file_types=[".pdf",".txt",".epub",".docx",".md",".fb2",".html"])
                        upl_btn = gr.Button("📥 Загрузить и индексировать", variant="primary")
                    with gr.Column(scale=1):
                        gr.Markdown("#### Действия")
                        idx = gr.Button("🔄 Индексировать папку books/", variant="secondary")
                        stats = gr.Button("📊 Статистика")
                        clr_kb = gr.Button("🗑️ Очистить базу", variant="stop")
                res = gr.Textbox(label="Результат", lines=10)
                upl_btn.click(on_add_book, [upl], [res])
                idx.click(on_index_books, outputs=[res])
                stats.click(on_get_stats, outputs=[res])
                clr_kb.click(on_clear_kb, outputs=[res])

            with gr.TabItem("📁 Файлы", id="files"):
                gr.Markdown("### Созданные документы")
                ref = gr.Button("🔄 Обновить список")
                lst = gr.Textbox(label="Файлы", lines=15, value=list_output_files)
                ref.click(list_output_files, outputs=[lst])
                gr.Markdown(f"📂 Папка: `{config.OUTPUT_DIR}`")

            with gr.TabItem("⚙️ Настройки", id="settings"):
                info = gr.Markdown(value=get_model_info)
                gr.Button("🔄 Обновить информацию").click(get_model_info, outputs=[info])
    return app

if __name__ == "__main__":
    for d in [config.BOOKS_DIR, config.OUTPUT_DIR, config.MODELS_DIR, config.DATA_DIR]:
        os.makedirs(d, exist_ok=True)
    print("="*60 + "\n  📚 Study AI Assistant\n  Запуск GUI...\n" + "="*60)
    app = create_gui()
    app.launch(
        server_port=config.GUI_PORT,
        share=config.GUI_SHARE,
        inbrowser=True,
        theme=gr.themes.Soft(primary_hue="indigo", secondary_hue="purple", neutral_hue="slate"),
        css=CSS
    )
