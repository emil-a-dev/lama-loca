# Памятка: установка и настройка Vulkan (Linux + Intel GPU) для локальных LLM

> **Цель**: запуск Qwen2.5 и других LLM локально с ускорением на Intel iGPU/Arc через Vulkan backend (llama.cpp / llama-cpp-python / Lama Loca).

---

## 1. Общая схема для Linux

Для Intel на Linux Vulkan — это связка:

- ядро + прошивка Intel GPU (из дистрибутива);
- драйвер Mesa с поддержкой Vulkan для Intel (`vulkan-intel` / `mesa-vulkan-drivers`);[web:7][web:24]
- загрузчик Vulkan (`vulkan-icd-loader`, обычно ставится автоматически);[web:7][web:29]
- (опционально) Vulkan SDK для разработки/отладки.

---

## 2. Установка Vulkan для Intel на популярных дистрибутивах

### 2.1. Arch Linux / Manjaro / EndeavourOS

```bash
sudo pacman -Syu
sudo pacman -S vulkan-icd-loader vulkan-intel lib32-vulkan-icd-loader lib32-vulkan-intel
```
[web:7][web:21][web:24][web:30]

После установки в системе появятся:

- `libvulkan_intel.so` (драйвер Mesa для Intel);[web:21]
- манифесты ICD `intel_icd.json` / `intel_hasvk_icd.json` в `/usr/share/vulkan/icd.d/`.[web:21]

### 2.2. Ubuntu / Debian / Linux Mint

```bash
sudo apt update
sudo apt install vulkan-tools libvulkan1 mesa-vulkan-drivers
```
[web:18][web:25][web:28]

Для 32‑битных игр/приложений (Steam и т.п.):

```bash
sudo apt install mesa-vulkan-drivers:i386
```
[web:25][web:28]

Для Intel iGPU достаточно именно Mesa‑пакета `mesa-vulkan-drivers`, он включает поддержку Intel.[web:25][web:20]

### 2.3. Fedora

```bash
sudo dnf install vulkan vulkan-tools mesa-vulkan-drivers
```
[web:18]

### 2.4. openSUSE / SLES

```bash
sudo zypper install vulkan libvulkan1 vulkan-utils mesa-vulkan-drivers
```
[web:18]

---

## 3. Проверка наличия Vulkan и Intel ICD

### 3.1. Утилиты

Убедитесь, что установлены `vulkan-tools` / `vulkan-utils`:

```bash
# Arch
sudo pacman -S vulkan-tools

# Debian/Ubuntu
sudo apt install vulkan-tools

# Fedora
sudo dnf install vulkan-tools
```
[web:7][web:18]

### 3.2. Проверка через vulkaninfo

```bash
vulkaninfo | less
```

Проверьте, что:

- команда выполняется без ошибок (нет «failed to initialize»);[web:18]
- в разделе устройств (`GPU0`, `GPU1`) есть Intel GPU (например, `Intel(R) Iris(R) Xe Graphics`, `Mesa Intel(R) UHD Graphics`);[web:7]
- версия Vulkan не ниже 1.1.

### 3.3. Проверка ICD‑файлов

```bash
ls /usr/share/vulkan/icd.d/
```

Ожидаемо увидеть файлы:

- `intel_icd.x86_64.json` / `intel_hasvk_icd.json` (название может слегка отличаться).[web:7][web:21][web:22]

Если их нет — пакет `vulkan-intel` / `mesa-vulkan-drivers` не установлен или установлен некорректно.[web:7][web:24]

---

## 4. Управление выбором драйвера (VK_DRIVER_FILES)

На гибридных системах (например, Intel + dGPU) Vulkan‑загрузчик может выбрать «не тот» ICD.[web:7]

Чтобы явно указать Intel‑драйвер:

```bash
export VK_DRIVER_FILES=/usr/share/vulkan/icd.d/intel_icd.x86_64.json
```
[web:7][web:21][web:22]

Для запуска конкретного приложения/LLM:

```bash
VK_DRIVER_FILES=/usr/share/vulkan/icd.d/intel_icd.x86_64.json \
my-llm-engine --model path/to/model.gguf
```

ArchWiki также предлагает перечислять несколько ICD через двоеточие, если нужны Intel + примус‑обёртка и т.п.[web:7]

---

## 5. Установка и запуск LLM с Vulkan backend

### 5.1. Python‑окружение

```bash
python3.11 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
```

### 5.2. Установка llama-cpp-python (если используете Python‑обёртку)

```bash
pip install llama-cpp-python[vulkan]
```

Если бинарей с Vulkan под вашу платформу нет, потребуется сборка из исходников с включённым Vulkan и установленными заголовками/библиотеками (обычно достаточно системных пакетов `vulkan-headers` / `vulkan-loader` / `mesa-vulkan-drivers`).[web:7][web:17]

### 5.3. Загрузка модели Qwen2.5 в формате GGUF

Рекомендуется использовать единый GGUF‑файл из репозитория `bartowski` под llama.cpp (как и в Windows‑памятке):[page:1]

```bash
# пример через huggingface-cli (Linux)
huggingface-cli download bartowski/Qwen2.5-7B-Instruct-GGUF \
  Qwen2.5-7B-Instruct-Q4_K_M.gguf \
  --local-dir models \
  --local-dir-use-symlinks False

mv models/Qwen2.5-7B-Instruct-Q4_K_M.gguf models/model.gguf
```

---

## 6. Пример запуска LLM с Vulkan (CLI)

Пример для бинарника `llama.cpp`:

```bash
VK_DRIVER_FILES=/usr/share/vulkan/icd.d/intel_icd.x86_64.json \
./main -m models/model.gguf \
       --n-predict 64 \
       --ctx-size 4096 \
       --n-gpu-layers 20 \
       --vulkan \
       -p "Привет, кто ты?"
```

Признаки корректного запуска:

- в консоли есть строки вида `ggml_vulkan: Using Intel(R) ...`;[web:7]
- ответ генерируется без ошибок `VK_ERROR_DEVICE_LOST` или `out of memory`.

---

## 7. Настройки производительности (Intel iGPU / Arc)

Рекомендации (подредактируйте под конкретный GPU и ОЗУ):

- `--n-gpu-layers`  
  - Intel Iris Xe: 10–24 слоёв;  
  - Intel Arc (настольные): 24+ слоёв.  
- `--ctx-size` — 2048–4096 токенов; большие значения существенно увеличивают расход памяти.  
- `--n-threads` — равно числу физических/логических ядер CPU.  
- квантизация модели — Q4\_K / Q4\_0 для баланса качество/память.

---

## 8. Диагностика типичных проблем

| Проблема                                                     | Возможная причина / решение                                                                                           |
|--------------------------------------------------------------|------------------------------------------------------------------------------------------------------------------------|
| `vulkaninfo` не запускается или падает                      | Не установлены `vulkan-tools` / `vulkan-utils` или нет `libvulkan1` → доустановить нужные пакеты                      |
| `vulkaninfo` не показывает Intel GPU                         | Отсутствует `vulkan-intel` / `mesa-vulkan-drivers` → установить соответствующий пакет                                  |
| LLM пишет «No device for the display GPU found»              | Неправильный ICD или гибридная графика → задать `VK_DRIVER_FILES` на Intel ICD                                        |
| Ошибки `anv_device.c` / проблемы с загрузкой Intel ICD       | Проверьте наличие `intel_icd.json` и пути в `VK_DRIVER_FILES`; сверяйтесь с рекомендациями Mesa/ArchWiki              |
| `VK_ERROR_OUT_OF_DEVICE_MEMORY` / вылет при загрузке модели  | Слишком большая модель или много слоёв на GPU → уменьшить `--n-gpu-layers`, контекст, взять меньшую/сильнее сжатую модель |
| Очень низкая скорость генерации                              | Старое ядро/модуль Mesa, энергосберегающий режим → обновить систему, включить производительный профиль питания        |

---

## 9. Что сохранить рядом с этой памяткой

В каталоге проекта под Linux удобно держать:

- `DRIVER_INFO_LINUX.md` — версии ядра, Mesa (`glxinfo -B`), пакеты `mesa-vulkan-drivers` / `vulkan-intel`;[web:7][web:24]
- `VK_ENV_SAMPLE.sh` — пример экспорта `VK_DRIVER_FILES` и запуска `main`;  
- `MODEL_INFO.md` — список моделей GGUF (размер, квантизация);  
- `RUN_NOTES_LINUX.md` — реальные настройки (`--n-gpu-layers`, `--ctx-size`, скорость токенов, лимиты памяти).

Так легче воспроизводить рабочую конфигурацию на других машинах или после переустановки системы.
