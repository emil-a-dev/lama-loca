# RUN_NOTES: Qwen2.5‑14B + Vulkan (Intel Iris Xe)

Практические заметки по запуску и производительности на текущем ноутбуке (Intel Iris Xe, 12 логических ядер, 16+ GB RAM). Модель: **Qwen2.5‑14B Instruct Q4_K_M (GGUF)**.

---

## 1. Базовая конфигурация Llama

```python
from llama_cpp import Llama

MODEL = r"C:\Users\petri\MyPrograms\lama-loca-vulkan\models\model.gguf"

llm = Llama(
    model_path=MODEL,
    n_ctx=4096,
    n_gpu_layers=50,
    n_threads=8,
    verbose=False,
)
```

- `n_ctx=4096` — меньше тренировочного (`32768`), но достаточно для типичных диалогов.  
- `n_threads=8` при 12 логических ядрах даёт лучший баланс загрузки CPU/памяти.  
- `n_gpu_layers=50` — оптимум по скорости для Vulkan на Iris Xe (см. ниже).

---

## 2. Бенч: CPU vs Vulkan (256 токенов)

Промпт: короткое английское описание Vulkan‑backend’а, `max_tokens=256`.

### Режимы и скорость

- CPU only (`n_gpu_layers=0`, `n_threads≈8`)  
  → ~3.22 токен/с.

- Vulkan, `n_gpu_layers=40`, `n_threads≈8`  
  → ~3.37 токен/с.

- Vulkan, `n_gpu_layers=50`, `n_threads=8`  
  → ~3.71–3.76 токен/с (лучший результат, +15 % к CPU).

- Vulkan, `n_gpu_layers=60`, `n_threads=8`  
  → ~3.46 токен/с (начинается деградация).

- Vulkan, `n_gpu_layers=-1` (все слои на GPU), `n_threads=8`  
  → ~3.30–3.51 токен/с.

Вывод: для этой конфигурации **оптимально `n_gpu_layers≈50`**. Больше слоёв на iGPU приводит к росту накладных расходов и потере скорости.

---

## 3. Влияние `n_threads` при `n_gpu_layers=50`

При фиксированном `n_gpu_layers=50` и контексте 4096 / 256 токенов:

- `n_threads=8`  
  → ~3.76 токен/с.

- `n_threads=10`  
  → ~3.63 токен/с (хуже, чем 8 потоков).

- `n_threads=1`  
  → ~3.54 токен/с.

Оптимум — **8 потоков** при 12 логических ядрах: CPU загружен эффективно, но не «душит» iGPU и не уходит в избыточный overhead потоков.

---

## 4. Наблюдения по загрузке CPU/GPU

- При `n_gpu_layers=0` CPU загружен сильно, iGPU почти свободен, скорость ~3.22 t/s.  
- При `n_gpu_layers=40–50` видно падение загрузки CPU и рост нагрузки на iGPU, при этом скорость повышается до 3.37–3.76 t/s.  
- При `n_gpu_layers=60` и `-1` GPU перегружается/упирается в память, скорость падает.

То есть реальная совместная работа CPU+Vulkan достигается примерно в диапазоне 40–50 слоёв, дальше профит съедается памятью и накладными расходами.

---

## 5. Рекомендованная «боeвая» конфигурация

Для Qwen2.5‑14B Instruct Q4_K_M на этой машине:

- `n_ctx = 4096`  
- `n_gpu_layers = 50`  
- `n_threads = 8`  
- `max_tokens` — по задаче (обычно 256–1024)  

Пример:

```python
llm = Llama(
    model_path=r"C:\Users\petri\MyPrograms\lama-loca-vulkan\models\model.gguf",
    n_ctx=4096,
    n_gpu_layers=50,
    n_threads=8,
    verbose=False,
)

resp = llm("Hello", max_tokens=256)
print(resp["choices"]["text"])
```

Если начнутся OOM/краши:

- сперва уменьшить `n_gpu_layers` до 40–45;  
- затем уменьшить `n_ctx`;  
- при необходимости перейти на более лёгкую модель (7B/3B или более сильную квантизацию).

---