# Памятка: установка и настройка Vulkan (Windows + Intel GPU) для локальных LLM

> **Цель**: запуск Qwen2.5 (и других LLM) локально с ускорением на Intel Iris Xe / Arc через Vulkan backend (llama.cpp / llama-cpp-python / Lama Loca).

---

## 1. Требования

| Компонент | Минимум                           | Рекомендуется                    |
|----------|------------------------------------|----------------------------------|
| ОС       | Windows 10 64-bit (21H2+)          | Windows 11 23H2+                 |
| GPU      | Intel Iris Xe / UHD 7+ Gen         | Intel Arc A‑/B‑Series / Iris Xe |
| RAM      | 8 GB                               | 16+ GB                           |
| Python   | 3.11                               | 3.11+                            |
| Драйвер  | Intel Graphics 101.6500+ с Vulkan  | Последний WHQL с сайта Intel    |

---

## 2. Обновление драйвера Intel GPU (включая Vulkan)

1. Откройте страницу драйвера Intel Arc & Iris Xe Graphics (Windows).  
2. Скачайте последний WHQL‑драйвер под вашу версию Windows (x64).  
3. Запустите установщик, выберите **«Полная установка»** (Vulkan runtime ставится вместе с драйвером).  
4. Дождитесь завершения и перезагрузите ПК.

> Если стоит OEM‑драйвер, при отказе установки используйте ZIP‑версию драйвера и обновление через «Диспетчер устройств» → «Обновить драйвер» → «Выполнить поиск драйверов на этом компьютере».

---

## 3. Установка Vulkan SDK (для проверки и сборки)

SDK не обязателен для простого запуска готовых бинарей, но **нужен**, если:
- собираете `llama.cpp` / `llama-cpp-python` с Vulkan;
- хотите использовать `vulkaninfo` и другие утилиты.

1. Скачайте Vulkan SDK с https://vulkan.lunarg.com.  
2. Установите в путь без кириллицы, например:  
   `C:\VulkanSDK\1.4.xxxxx\`  
3. Убедитесь, что установщик добавил `Bin` и `Lib` в `PATH` / `LIB`.  
   При необходимости добавьте вручную:
   - `C:\VulkanSDK\1.4.xxxxx\Bin` → в PATH  
   - `C:\VulkanSDK\1.4.xxxxx\Lib` → в LIB

---

## 4. Проверка Vulkan на Windows

Откройте PowerShell и выполните:

```powershell
vulkaninfo | Select-String "GPU" -Context 0,3
```

Ожидаемо:
- команда выполняется без ошибок;
- среди устройств есть `Intel(R) Iris(R) Xe Graphics` или `Intel(R) Arc(...)`;
- выводится версия Vulkan 1.2+.

Если `vulkaninfo` «не найден»:
- проверьте установку SDK;
- закройте/откройте терминал после установки;
- при необходимости переустановите драйвер Intel с опцией полной установки.

---

## 5. Установка llama-cpp-python с поддержкой Vulkan

### 5.1. Базовая установка Python‑окружения

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install --upgrade pip
```

### 5.2. Установка с Vulkan backend

Вариант через pip (если есть готовые колёса с Vulkan):

```powershell
pip install llama-cpp-python[vulkan]
```

Если требуется сборка из исходников:
1. Убедитесь, что Vulkan SDK установлен и `vulkan-1.lib` доступен.  
2. Установите CMake и компилятор (MSVC / Build Tools).  
3. Соберите по инструкции проекта (llama.cpp / llama-cpp-python) с флагом Vulkan.

Типичные ошибки:
- `vulkan-1.lib not found` → добавить путь `C:\VulkanSDK\1.4.xxxxx\Lib` в LIB / CMAKE_PREFIX_PATH.  
- ошибки `glslc` → убедиться, что `glslc.exe` из SDK в PATH.

---

## 6. Загрузка модели Qwen2.5 в формате GGUF (репозиторий bartowski)

Рекомендуется использовать единый GGUF‑файл из репозитория `bartowski` (под llama.cpp / Vulkan).

Пример команды (как мы использовали в проекте):

```powershell
hf download bartowski/Qwen2.5-7B-Instruct-GGUF `
"Qwen2.5-7B-Instruct-Q4_K_M.gguf" `
--local-dir models `
--local-dir-use-symlinks False

Rename-Item models\Qwen2.5-7B-Instruct-Q4_K_M.gguf models\model.gguf
```

> При недостатке памяти можно взять 3B‑вариант или более агрессивную квантизацию (Q3 / Q4\_0).

---

## 7. Запуск LLM с Vulkan (пример для Lama Loca / llama.cpp)

### 7.1. Быстрый тест backend’а

Если есть бинарь `main` / `llama-vulkan`:

```powershell
.\main.exe --model models\model.gguf --n-predict 32 --prompt "Привет, кто ты?" --vulkan
```

Признаки успеха:
- в логе есть строка наподобие  
  `ggml_vulkan: Using Intel(R) Iris(R) Xe Graphics`  
- модель не падает по OOM, выдаёт ответ.

### 7.2. Пример запуска проекта с GUI (lama-loca / Study AI Assistant)

```powershell
.\.venv\Scripts\Activate.ps1
python main.py
```

Ожидаемо:
- в консоли — строка про использование Vulkan и Intel GPU;
- открывается браузер на `http://localhost:7860`;
- модель отвечает на запросы.

---

## 8. Настройки производительности для Intel Iris Xe / Arc

Основные параметры (в `config.py` или CLI проекта):

- `LLM_N_THREADS` — 4–8 (по числу ядер / потоков CPU).  
- `LLM_N_BATCH` — 64–128 (больше — быстрее, но выше расход памяти).  
- `LLM_GPU_LAYERS` — число слоёв на GPU (зависит от VRAM / iGPU‑RAM):  
  - Iris Xe: 15–25 слоёв;  
  - Arc A770: 30+ слоёв.  
- `LLM_CONTEXT_SIZE` — 4096–8192 токенов для умеренной нагрузки.

При нехватке памяти:
- уменьшите `LLM_GPU_LAYERS`;  
- уменьшите `LLM_CONTEXT_SIZE`;  
- используйте меньшую модель (3B / более сильная квантизация).

---

## 9. Типичные проблемы и решения

| Проблема                               | Причина / Решение                                                                                  |
|----------------------------------------|-----------------------------------------------------------------------------------------------------|
| `vulkaninfo` отсутствует               | Не установлен/не в PATH Vulkan SDK → переустановка SDK / правка PATH                               |
| LLM не видит Vulkan                    | llama-cpp собран без Vulkan или запускается без флага backend’a → пересборка / запуск с `--vulkan` |
| Используется не Intel, а другая GPU    | В гибридных системах приоритет может перейти к другому адаптеру → настройка драйверов / backend’a  |
| Out of memory при загрузке модели      | Слишком большая модель / много слоёв на GPU → меньшая модель, меньше `LLM_GPU_LAYERS`              |
| Низкая скорость                        | Закрыть тяжёлые приложения, уменьшить контекст, настроить `LLM_N_BATCH`, обновить драйвер Intel    |

---

## 10. Что хранить рядом с этой памяткой

Рядом с `VULKAN_SETUP.md` в корне проекта рекомендуется держать:

- `DRIVER_VERSION.txt` — текущая версия Intel драйвера и дата обновления.  
- `MODEL_INFO.md` — список моделей (`model.gguf`, размер, тип квантизации).  
- `RUN_NOTES.md` — ваши рабочие настройки (`LLM_GPU_LAYERS`, `CONTEXT_SIZE`, реальная скорость, поведение).  

С такой связкой всегда понятно, на какой конфигурации что именно работало.
