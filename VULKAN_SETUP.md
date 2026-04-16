# Памятка: установка и настройка Vulkan (Windows + Intel GPU) для локальных LLM

> **Цель**: запуск Qwen2.5 (и других LLM) локально с ускорением на Intel Iris Xe / Arc через Vulkan backend (`llama.cpp` / `llama-cpp-python` / Lama Loca).

---

## 1. Требования

| Компонент | Минимум                           | Рекомендуется                    |
|----------|------------------------------------|----------------------------------|
| ОС       | Windows 10 64-bit (21H2+)          | Windows 11 23H2+                 |
| GPU      | Intel Iris Xe / UHD 7+ Gen         | Intel Arc A‑/B‑Series / Iris Xe |
| RAM      | 8 GB                               | 16+ GB                           |
| Python   | 3.11                               | 3.11 (отдельное venv)           |
| Драйвер  | Intel Graphics с поддержкой Vulkan | Последний WHQL с сайта Intel    |

---

## 2. Драйвер Intel GPU

1. Скачать последний WHQL‑драйвер **Intel Arc & Iris Xe Graphics** с сайта Intel.  
2. Установить с опцией **«Полная установка»** (Vulkan runtime входит в состав).  
3. Перезагрузить ПК.

При проблемах с OEM‑драйвером — использовать ZIP‑версию и обновление через «Диспетчер устройств».

---

## 3. Установка Vulkan SDK

Нужен для сборки и утилит (`vulkaninfo`, `glslc`).

1. Скачать SDK с <https://vulkan.lunarg.com>.  
2. Установить, например, в `C:\VulkanSDK\1.4.341.1\` (без кириллицы в пути).  
3. Проверить/добавить в переменные среды:

```bat
set PATH=C:\VulkanSDK\1.4.341.1\Bin;%PATH%
set LIB=C:\VulkanSDK\1.4.341.1\Lib
```

---

## 4. Проверка Vulkan

В PowerShell:

```powershell
vulkaninfo | Select-String "GPU" -Context 0,3
```

Ожидаем:

- команда выполняется без ошибок;  
- среди устройств есть `Intel(R) Iris(R) Xe Graphics` / `Intel(R) Arc(...)`;  
- версия Vulkan 1.2+.

Если `vulkaninfo` не найден — проверить PATH, переоткрыть терминал, при необходимости переустановить драйвер/SDK.

---

## 5. Подготовка Python‑окружения

В корне проекта:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install --upgrade pip
```

---

## 6. Клон и подготовка llama-cpp-python (из git)

Работаем в `C:\llama-cpp-python`, чтобы пути были короткими:

```bat
cd C:\
git clone https://github.com/abetlen/llama-cpp-python.git
cd C:\llama-cpp-python
git submodule update --init --recursive
```

После этого в `vendor\llama.cpp` должен быть `CMakeLists.txt` и подкаталоги `ggml`, `tools\mtmd` и т.п.

---

## 7. Переменные окружения для сборки с Vulkan

Все команды — в **x64 Native Tools Command Prompt for VS 2022**.

```bat
cd C:\llama-cpp-python

mkdir C:\t 
set TEMP=C:\t
set TMP=C:\t

set VULKAN_SDK=C:\VulkanSDK\1.4.341.1
set VK_SDK_PATH=C:\VulkanSDK\1.4.341.1
set LIB=C:\VulkanSDK\1.4.341.1\Lib

set CMAKE_ARGS=-DGGML_VULKAN=on

echo %CMAKE_ARGS%
```

Важно: имя переменной **без пробелов**, значение — одна строка без лишних кавычек.

---

## 8. Сборка и установка llama-cpp-python

В том же окне:

```bat
pip uninstall -y llama-cpp-python
pip install . --no-cache-dir
```

Признаки корректной конфигурации CMake:

- присутствуют строки `Found Vulkan: ... Vulkan found` и `Including Vulkan backend`;  
- нет ошибок с путями вида `C:/llama-cpp-python/VulkanSDK...Include`.

В конце установки — `Successfully built ...` и `Successfully installed llama_cpp_python-...`.

---

## 9. Загрузка модели Qwen2.5 в формате GGUF

Пример для Qwen2.5‑14B Instruct (Q4_K_M):

```powershell
hf download bartowski/Qwen2.5-14B-Instruct-GGUF `
"Qwen2.5-14B-Instruct-Q4_K_M.gguf" `
--local-dir models

Rename-Item models\Qwen2.5-14B-Instruct-Q4_K_M.gguf models\model.gguf
```

Параметр `--local-dir-use-symlinks False` устарел и больше не нужен.

При загрузке модели (`verbose=True`) в логе должны быть метаданные:

- `general.name = Qwen2.5 14B Instruct`;  
- `file type = Q4_K - Medium`;  
- `file size ≈ 8.37 GiB (4.87 BPW)`.

---

## 10. Проверка работы Vulkan в Python

Минимальный пример:

```python
from llama_cpp import Llama

llm = Llama(
    model_path=r"C:\Users\petri\MyPrograms\lama-loca-vulkan\models\model.gguf",
    n_ctx=4096,
    n_gpu_layers=50,
    n_threads=8,
    verbose=True,
)
```

В начале вывода должны появиться строки:

- `ggml_vulkan: Found ... Vulkan devices:`  
- строка с `Intel(R) Iris(R) Xe Graphics ...`;  
- `llama_context: enumerating backends` и `llama_context: backend_ptrs.size() = 2`;  
- `sched_reserve:    Vulkan0 compute buffer size = ... MiB` и `Vulkan_Host ...`.

Это означает, что Vulkan‑backend активен и реально резервирует буферы на GPU.

Если этих строк нет и все слои `assigned to device CPU`, значит используется CPU‑сборка.

---

## 11. Типичные проблемы

| Проблема                                            | Причина / решение                                                                                     |
|-----------------------------------------------------|--------------------------------------------------------------------------------------------------------|
| `vulkaninfo` не найден                             | SDK не установлен или не в PATH → добавить `Bin` в PATH или переустановить SDK                        |
| CMake ищет `C:/llama-cpp-python/VulkanSDK...Include`| Старые/кривые переменные → явно задать `VULKAN_SDK`, `CMAKE_ARGS`, пересобрать                        |
| В логе нет `ggml_vulkan`                           | Используется CPU‑сборка или не включён `GGML_VULKAN=on` → пересборка из git                           |
| Out of memory                                      | Слишком много слоёв на GPU или большой контекст → уменьшить `n_gpu_layers`, `n_ctx`, взять меньшую модель |
| Скорость Vulkan ≈ CPU                              | Недостаточно слоёв на GPU или короткий тест → поднять `n_gpu_layers` и увеличить длину генерации      |
