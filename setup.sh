# =============================================================
# Study AI Assistant — скрипт установки (обновлён)
# =============================================================
set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR"

echo "📚 Study AI Assistant — Установка"
echo "Python 3.11+ | Intel GPU Vulkan/SYCL support"

# 1. Python проверка
if ! command -v python3.11 &> /dev/null; then
    echo "⚠️ Python 3.11 не найден, пробуем python3..."
    PY_CMD="python3"
else
    PY_CMD="python3.11"
fi

$PY_CMD -c "import sys; assert sys.version_info >= (3,11), 'Нужен Python 3.11+'" || {
    echo "❌ Требуется Python 3.11 или выше"
    exit 1
}

# 2. Виртуальное окружение
[ ! -d "venv" ] && $PY_CMD -m venv venv
source venv/bin/activate
pip install --upgrade pip -q

# 3. Определение GPU и выбор бэкенда
echo ""
echo "🔍 Определение аппаратного ускорения..."

# Проверка Intel GPU
if lspci 2>/dev/null | grep -qi "intel.*graphics\|intel.*arc\|intel.*iris"; then
    echo "  ✓ Обнаружена Intel GPU"
    
    # Проверка Vulkan
    if command -v vulkaninfo &>/dev/null && vulkaninfo --summary 2>/dev/null | grep -qi "intel"; then
        GPU_BACKEND="vulkan"
        echo "  ✓ Vulkan доступен → используем GGML_VULKAN"
        
    # Проверка SYCL/oneAPI
    elif [ -f "/opt/intel/oneapi/setvars.sh" ] || command -v icx &>/dev/null; then
        GPU_BACKEND="sycl"
        echo "  ✓ oneAPI/SYCL доступен → используем GGML_SYCL"
    else
        GPU_BACKEND="cpu"
        echo "  ⚠ Vulkan/SYCL не настроен → CPU режим"
        echo "  💡 Для Vulkan: установите драйвер и vulkan-utils"
        echo "  💡 Для SYCL: установите Intel oneAPI Base Toolkit"
    fi
else
    GPU_BACKEND="cpu"
    echo "  → Intel GPU не обнаружена, используем CPU"
fi

# 4. Установка зависимостей с нужным бэкендом
echo ""
echo "📦 Установка зависимостей..."

case $GPU_BACKEND in
    vulkan)
        echo "  → Установка с Vulkan backend..."
        CMAKE_ARGS="-DGGML_VULKAN=on" pip install -r requirements.txt -q
        ;;
    sycl)
        echo "  → Установка с SYCL backend (требуется oneAPI)..."
        if [ -f "/opt/intel/oneapi/setvars.sh" ]; then
            source /opt/intel/oneapi/setvars.sh
        fi
        CMAKE_ARGS="-DGGML_SYCL=on -DCMAKE_C_COMPILER=icx -DCMAKE_CXX_COMPILER=icpx" \
            pip install -r requirements.txt -q
        ;;
    *)
        echo "  → Установка с CPU backend..."
        pip install -r requirements.txt -q
        ;;
esac

# 5. Директории и модель (без изменений)
mkdir -p books output data models
# ... [остальная логика установки модели] ...

echo "✅ Установка завершена!"
echo ""
echo "Запуск: source venv/bin/activate && python main.py"
