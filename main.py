import sys
import os
import io
import threading
import time
import logging
import shutil
from typing import List, Dict, Any

# Настройка логирования для отладки
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

import gradio as gr
import config
from src.llm_engine import LLMEngine
from src.knowledge_base import KnowledgeBase
from src.document_generator import DocumentGenerator
from src.presentation_generator import PresentationGenerator

# Ленивая инициализация
llm: LLMEngine = None
kb: KnowledgeBase = None
doc_gen = DocumentGenerator()
pres_gen = PresentationGenerator()

# Блокировки для потокобезопасности
llm_lock = threading.Lock()
kb_lock = threading.Lock()

CSS = """
.gradio-container{max-width:1200px!important}
.main-title{text-align:center;background:linear-gradient(135deg,#667eea 0%,#764ba2 100%);-webkit-background-clip:text;-webkit-text-fill-color:transparent;font-size:2.5em!important;font-weight:bold;margin-bottom:0.2em}
.subtitle{text-align:center;color:#666;font-size:1.1em;margin-bottom:1em}
.loading-text{color:#667eea;text-align:center;padding:20px}
footer{display:none!important}
"""

def init_kb():
    """Инициализация базы знаний с блокировкой"""
    global kb
    if kb is None:
        with kb_lock:
            if kb is None:
                try:
                    logger.info("Инициализация базы знаний...")
                    kb = KnowledgeBase()
                    logger.info("База знаний инициализирована")
                except Exception as e:
                    logger.error(f"Ошибка инициализации БД: {e}")
                    raise
    return kb

def init_llm():
    """Инициализация LLM с блокировкой"""
    global llm
    if llm is None:
        with llm_lock:
            if llm is None:
                try:
                    logger.info("Инициализация LLM...")
                    llm = LLMEngine()
                    logger.info("LLM инициализирован")
                except Exception as e:
                    logger.error(f"Ошибка инициализации LLM: {e}")
                    raise
    return llm

def check_model_loaded():
    """Проверка загрузки модели с прогрессом"""
    try:
        llm = init_llm()
        if not llm.is_loaded:
            logger.info("Начинаем загрузку модели...")
            llm.load()
            logger.info("Модель загружена")
        return True
    except Exception as e:
        logger.error(f"Ошибка загрузки модели: {e}")
        return False

def on_index_books():
    try:
        k = init_kb()
        r = k.index_all_books()
        s = k.stats()
        res = f"{r}\n\n📊 Статистика:\n  Книг: {s['total_books']}\n  Фрагментов: {s['total_chunks']}"
        if s['books']: 
            res += "\n  Книги: " + ", ".join(s['books'])
        return res
    except Exception as e:
        logger.error(f"Ошибка индексации: {e}")
        return f"❌ Ошибка: {e}"

def on_add_book(files):
    if not files: 
        return "Выберите файлы"
    try:
        k = init_kb()
        res = []
        for f in files:
            name = os.path.basename(f.name if hasattr(f, 'name') else f)
            dest = os.path.join(config.BOOKS_DIR, name)
            shutil.copy2(f.name if hasattr(f, 'name') else f, dest)
            res.append(k.add_book(dest))
        s = k.stats()
        return "\n".join(res) + f"\n\n📊 Всего: {s['total_books']} книг, {s['total_chunks']} фрагментов"
    except Exception as e:
        logger.error(f"Ошибка добавления книги: {e}")
        return f"❌ Ошибка: {e}"

def on_clear_kb():
    try: 
        return init_kb().clear()
    except Exception as e:
        logger.error(f"Ошибка очистки: {e}")
        return f"❌ Ошибка: {e}"

def on_get_stats():
    try:
        s = init_kb().stats()
        t = f"📚 Книг: {s['total_books']}\n📄 Фрагментов: {s['total_chunks']}"
        if s['books']: 
            t += "\n\n📖 Книги:\n" + "\n".join(f"  • {b}" for b in s['books'])
        else: 
            t += "\n\n⚠️ Книги не добавлены."
        return t
    except Exception as e:
        logger.error(f"Ошибка статистики: {e}")
        return f"❌ Ошибка: {e}"

def generate_document(topic, doc_type, fmt):
    if not topic.strip(): 
        return "Введите тему", None
    try:
        if not check_model_loaded():
            return "❌ Модель не загружена. Проверьте путь к модели.", None
        
        k, l = init_kb(), init_llm()
        t_map = {"Отчёт":"report","Конспект":"summary","Эссе":"essay","Анализ":"analysis","Подготовка к экзамену":"exam_prep"}
        
        logger.info(f"Поиск контекста для: {topic}")
        ctx = k.search(topic)
        
        logger.info(f"Генерация документа: {doc_type}")
        text = l.generate_with_context(config.PROMPTS[t_map.get(doc_type, "report")], topic, ctx, stream=False)
        
        out = {"Оба (DOCX + MD)":"both","DOCX":"docx","Markdown":"md"}.get(fmt, "both")
        ru = {"Отчёт":"отчёт","Конспект":"конспект","Эссе":"эссе","Анализ":"анализ","Подготовка к экзамену":"экзамен"}.get(doc_type, "документ")
        
        files = doc_gen.generate(text, topic, ru, out)
        return text, "✅ Сохранено:\n" + "\n".join(f"📁 {os.path.basename(f)}" for f in files) + f"\n\nПапка: {config.OUTPUT_DIR}"
    except FileNotFoundError as e:
        logger.error(f"Модель не найдена: {e}")
        return "❌ Модель не найдена. Скачайте модель и поместите в папку models/model.gguf", None
    except Exception as e:
        logger.error(f"Ошибка генерации: {e}")
        return f"❌ Ошибка: {e}", f"❌ {e}"

def generate_presentation(topic):
    if not topic.strip(): 
        return "Введите тему", None
    try:
        if not check_model_loaded():
            return "❌ Модель не загружена. Проверьте путь к модели.", None
        
        k, l = init_kb(), init_llm()
        ctx = k.search(topic)
        text = l.generate_with_context(config.PROMPTS["presentation"], topic, ctx, stream=False)
        fp = pres_gen.generate(text, topic)
        return text, f"✅ Презентация сохранена:\n📁 {os.path.basename(fp)}\n\nПапка: {config.OUTPUT_DIR}"
    except FileNotFoundError as e:
        logger.error(f"Модель не найдена: {e}")
        return "❌ Модель не найдена", None
    except Exception as e:
        logger.error(f"Ошибка генерации презентации: {e}")
        return f"❌ Ошибка: {e}", f"❌ {e}"

def chat_respond(message, history):
    """
    Чат с поддержкой стриминга для Gradio 6.10
    history - список словарей с ключами 'role' и 'content'
    """
    if not message.strip():
        yield history + [{"role": "user", "content": message}, {"role": "assistant", "content": "Пожалуйста, введите вопрос."}]
        return
    
    try:
        # Проверка загрузки модели
        if not check_model_loaded():
            yield history + [{"role": "user", "content": message}, {"role": "assistant", "content": "❌ Модель загружается... Пожалуйста, подождите и попробуйте снова через минуту."}]
            return
        
        k, l = init_kb(), init_llm()
        
        logger.info(f"Поиск контекста для вопроса: {message[:50]}")
        ctx = k.search(message)
        
        logger.info(f"Генерация ответа с стримингом...")
        
        # Создаем новую историю
        new_history = list(history) if history else []
        new_history.append({"role": "user", "content": message})
        new_history.append({"role": "assistant", "content": ""})
        
        # Отправляем начальное состояние
        yield new_history
        
        response = ""
        # Стриминг ответа
        for token in l.generate_with_context(config.PROMPTS["qa"], message, ctx, stream=True):
            response += token
            # Обновляем последнее сообщение ассистента
            new_history[-1] = {"role": "assistant", "content": response}
            yield new_history
            
        logger.info("Ответ полностью сгенерирован")
            
    except FileNotFoundError as e:
        logger.error(f"Модель не найдена: {e}")
        error_history = list(history) if history else []
        error_history.append({"role": "user", "content": message})
        error_history.append({"role": "assistant", "content": "❌ Модель не найдена. Пожалуйста, скачайте модель в папку models/"})
        yield error_history
    except Exception as e:
        logger.error(f"Ошибка чата: {e}")
        error_history = list(history) if history else []
        error_history.append({"role": "user", "content": message})
        error_history.append({"role": "assistant", "content": f"❌ Ошибка: {str(e)}"})
        yield error_history

def get_model_info():
    exists = os.path.exists(config.LLM_MODEL_PATH)
    size = f" ({os.path.getsize(config.LLM_MODEL_PATH)/(1024**3):.1f} GB)" if exists else ""
    status = "✅ Найдена" if exists else "❌ Не найдена"
    
    llm_status = "⏳ Не инициализирована"
    if llm is not None:
        llm_status = "✅ Загружена" if llm.is_loaded else "⏳ Ожидает загрузки"
    
    # Проверка наличия библиотек
    try:
        import llama_cpp
        llama_status = "✅"
    except ImportError:
        llama_status = "❌"
    
    try:
        import sentence_transformers
        st_status = "✅"
    except ImportError:
        st_status = "❌"
    
    return (f"## Состояние системы\n\n"
            f"### 📦 Зависимости\n"
            f"- **llama-cpp-python**: {llama_status}\n"
            f"- **sentence-transformers**: {st_status}\n\n"
            f"### 🤖 LLM Модель\n"
            f"- **Путь**: `{config.LLM_MODEL_PATH}`\n"
            f"- **Статус**: {status}{size}\n"
            f"- **Состояние LLM**: {llm_status}\n"
            f"- **Контекст**: {config.LLM_CONTEXT_SIZE} | **GPU слои**: {config.LLM_GPU_LAYERS}\n\n"
            f"### 🔍 Эмбеддинги & Реранкер\n"
            f"- **Embeddings**: `{config.EMBEDDING_MODEL}`\n"
            f"- **Reranker**: `{config.RERANKER_MODEL}` ({'✅' if config.USE_RERANKER else '❌'})\n\n"
            f"### 📁 Директории\n"
            f"- 📚 `{config.BOOKS_DIR}`\n"
            f"- 📁 `{config.OUTPUT_DIR}`\n"
            f"- 🤖 `{config.MODELS_DIR}`\n\n"
            f"### 💡 Инструкция по установке модели:\n"
            f"```bash\n"
            f"# Установка huggingface-hub\n"
            f"pip install huggingface-hub\n\n"
            f"# Скачивание модели TinyLlama (1.1 GB) - рекомендуется для начала\n"
            f"huggingface-cli download TheBloke/TinyLlama-1.1B-GGUF tinyllama-1.1b-q4_k_m.gguf --local-dir models/\n"
            f"move models\\tinyllama-1.1b-q4_k_m.gguf models\\model.gguf\n\n"
            f"# Или скачивание модели Qwen2.5-7B (4.5 GB) - для лучшего качества\n"
            f"huggingface-cli download bartowski/Qwen2.5-7B-Instruct-GGUF Qwen2.5-7B-Instruct-Q4_K_M.gguf --local-dir models/\n"
            f"move models\\Qwen2.5-7B-Instruct-Q4_K_M.gguf models\\model.gguf\n"
            f"```")

def list_output_files():
    if not os.path.exists(config.OUTPUT_DIR): 
        return "Пока нет созданных документов"
    try:
        files = []
        for f in sorted(os.listdir(config.OUTPUT_DIR), reverse=True):
            fpath = os.path.join(config.OUTPUT_DIR, f)
            if os.path.isfile(fpath):
                sz = os.path.getsize(fpath)
                if sz < 1024**2:
                    files.append(f"📄 {f} ({sz/1024:.1f} KB)")
                else:
                    files.append(f"📄 {f} ({sz/(1024**2):.1f} MB)")
        return "\n".join(files) if files else "Пока нет созданных документов"
    except Exception as e:
        return f"Ошибка: {e}"

def create_gui():
    """Создание GUI с поддержкой Gradio 6.10"""
    with gr.Blocks(title="Study AI Assistant") as app:
        gr.HTML('<div style="text-align:center;padding:20px 0"><h1 class="main-title">📚 Study AI Assistant</h1><p class="subtitle">Локальный ИИ-ассистент для учёбы — учится по вашим книгам</p></div>')
        
        with gr.Tabs():
            # Вкладка чата
            with gr.TabItem("💬 Чат", id="chat"):
                gr.Markdown("### Задайте вопрос по вашим книгам")
                
                # Chatbot для Gradio 6.10 - только базовые параметры
                chatbot = gr.Chatbot(
                    height=500, 
                    show_label=False,
                    label="Диалог"
                )
                
                with gr.Row():
                    inp = gr.Textbox(
                        placeholder="Введите вопрос...", 
                        show_label=False, 
                        scale=9, 
                        container=False,
                        lines=1
                    )
                    btn = gr.Button("Отправить", variant="primary", scale=1)
                
                clr = gr.Button("🗑️ Очистить чат", size="sm", variant="secondary")
                
                # Функция очистки чата
                def clear_chat():
                    return []
                
                # Привязка событий
                btn.click(chat_respond, [inp, chatbot], chatbot).then(
                    lambda: "", outputs=[inp]
                )
                inp.submit(chat_respond, [inp, chatbot], chatbot).then(
                    lambda: "", outputs=[inp]
                )
                clr.click(clear_chat, outputs=[chatbot])
            
            # Вкладка документов
            with gr.TabItem("📝 Документы", id="docs"):
                gr.Markdown("### Создание учебных документов")
                with gr.Row():
                    topic = gr.Textbox(label="Тема", placeholder="Введите тему...", scale=3)
                    dtype = gr.Dropdown(
                        choices=["Отчёт", "Конспект", "Эссе", "Анализ", "Подготовка к экзамену"], 
                        value="Отчёт", 
                        label="Тип", 
                        scale=1
                    )
                    fmt = gr.Dropdown(
                        choices=["Оба (DOCX + MD)", "DOCX", "Markdown"], 
                        value="Оба (DOCX + MD)", 
                        label="Формат", 
                        scale=1
                    )
                gen = gr.Button("🚀 Создать документ", variant="primary", size="lg")
                out = gr.Textbox(label="Сгенерированный текст", lines=20, max_lines=30)
                st = gr.Textbox(label="Статус", lines=3)
                gen.click(generate_document, [topic, dtype, fmt], [out, st])
            
            # Вкладка презентаций
            with gr.TabItem("📊 Презентации", id="pres"):
                gr.Markdown("### Создание презентаций PowerPoint")
                ptopic = gr.Textbox(label="Тема презентации", placeholder="Введите тему...")
                pgen = gr.Button("🚀 Создать презентацию", variant="primary", size="lg")
                pout = gr.Textbox(label="Структура презентации", lines=20, max_lines=30)
                pst = gr.Textbox(label="Статус", lines=3)
                pgen.click(generate_presentation, [ptopic], [pout, pst])
            
            # Вкладка книг
            with gr.TabItem("📖 Книги", id="books"):
                gr.Markdown("### Управление базой знаний")
                with gr.Row():
                    with gr.Column(scale=1):
                        gr.Markdown("#### 📥 Загрузить книги")
                        upl = gr.File(
                            label="Выберите файлы", 
                            file_count="multiple", 
                            file_types=[".pdf", ".txt", ".epub", ".docx", ".md", ".fb2", ".html"]
                        )
                        upl_btn = gr.Button("📥 Загрузить и индексировать", variant="primary")
                    with gr.Column(scale=1):
                        gr.Markdown("#### 🔧 Действия")
                        idx = gr.Button("🔄 Индексировать папку books/", variant="secondary")
                        stats = gr.Button("📊 Статистика", variant="secondary")
                        clr_kb = gr.Button("🗑️ Очистить базу", variant="stop")
                res = gr.Textbox(label="Результат", lines=10, max_lines=15)
                upl_btn.click(on_add_book, [upl], [res])
                idx.click(on_index_books, outputs=[res])
                stats.click(on_get_stats, outputs=[res])
                clr_kb.click(on_clear_kb, outputs=[res])
            
            # Вкладка файлов
            with gr.TabItem("📁 Файлы", id="files"):
                gr.Markdown("### Созданные документы")
                ref = gr.Button("🔄 Обновить список", variant="secondary")
                lst = gr.Textbox(label="Файлы", lines=15, value=list_output_files)
                ref.click(list_output_files, outputs=[lst])
                gr.Markdown(f"📂 **Папка с файлами:** `{config.OUTPUT_DIR}`")
                gr.Markdown("💡 *Файлы сохраняются автоматически при создании документов и презентаций*")
            
            # Вкладка настроек
            with gr.TabItem("⚙️ Настройки", id="settings"):
                info = gr.Markdown(value=get_model_info)
                refresh_btn = gr.Button("🔄 Обновить информацию", variant="secondary")
                refresh_btn.click(get_model_info, outputs=[info])
                
                gr.Markdown("---")
                gr.Markdown("### 🛠️ Настройки конфигурации")
                gr.Markdown(f"""
                **Параметры в config.py:**
                - Контекст модели: `{config.LLM_CONTEXT_SIZE}`
                - Максимум токенов: `{config.LLM_MAX_TOKENS}`
                - GPU слоёв: `{config.LLM_GPU_LAYERS}`
                - Размер чанка: `{config.CHUNK_SIZE}`
                - Использовать реранкер: `{config.USE_RERANKER}`
                """)
    
    return app

if __name__ == "__main__":
    # Создание необходимых папок
    for d in [config.BOOKS_DIR, config.OUTPUT_DIR, config.MODELS_DIR, config.DATA_DIR]:
        os.makedirs(d, exist_ok=True)
    
    print("="*60)
    print("  📚 Study AI Assistant")
    print("  Версия 2.0 - Gradio 6.10")
    print("="*60)
    print("\n⚠️ ВАЖНО:")
    print("1. Убедитесь, что модель скачана в папку models/model.gguf")
    print("2. Первый запрос будет медленным - модель загружается в память")
    print("3. Поддерживаемые форматы книг: PDF, TXT, EPUB, DOCX, MD, FB2, HTML")
    print("4. Для стриминга ответов используется генератор")
    print("\n🚀 Запуск GUI...\n")
    
    try:
        app = create_gui()
        # Переносим theme в launch() для Gradio 6.0
        app.launch(
            server_port=config.GUI_PORT,
            share=config.GUI_SHARE,
            inbrowser=True,
            css=CSS,
            quiet=False,
            show_error=True,
            theme=gr.themes.Soft(
                primary_hue="indigo", 
                secondary_hue="purple", 
                neutral_hue="slate"
            )
        )
    except KeyboardInterrupt:
        print("\n\n👋 Программа остановлена пользователем")
    except Exception as e:
        print(f"\n❌ Критическая ошибка: {e}")
        import traceback
        traceback.print_exc()
        input("\nНажмите Enter для выхода...")