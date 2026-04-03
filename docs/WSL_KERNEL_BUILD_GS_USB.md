# Збірка власного ядра WSL2 з `CONFIG_CAN_GS_USB`

Стандартне ядро Microsoft WSL2 не містить модуля **`gs_usb`** (CANable / candleLight). Нижче — збірка з репозиторію [microsoft/WSL2-Linux-Kernel](https://github.com/microsoft/WSL2-Linux-Kernel) з увімкненими **CAN** та **`CAN_GS_USB`**.

**Оцінка часу:** перша збірка часто **30–90 хв** залежно від CPU. Потрібно **~15–25 ГБ** місця для дерева джерел і артефактів.

**Ризики:** неправильний шлях до ядра або несумісна збірка можуть зробити WSL незапускним — тоді видаліть або закоментуйте рядок `kernel=` у `.wslconfig` і виконайте `wsl --shutdown`.

---

## 1. Підготовка (WSL Ubuntu)

У **тому самому дистрибутиві WSL**, де будете збирати:

```bash
sudo apt update
sudo apt install -y build-essential flex bison libssl-dev libelf-dev dwarves bc python3 git
```

Гілка ядра бажано **узгодити з поточним** `uname -r` (наприклад `6.6.x` → гілка `linux-msft-wsl-6.6.y`):

```bash
uname -r
```

---

## 2. Автоматично: скрипт проєкту

З каталогу проєкту в WSL:

```bash
cd "/mnt/c/RND/Projects/motor_can_ AK60-6 V3.0 KV80/scripts"
bash build_wsl_kernel_gs_usb.sh
```

Змінні оточення (опційно):

| Змінна | Значення за замовчуванням | Опис |
|--------|---------------------------|------|
| `WSL_KERNEL_BRANCH` | `linux-msft-wsl-6.6.y` | Гілка [WSL2-Linux-Kernel](https://github.com/microsoft/WSL2-Linux-Kernel) |
| `WSL_KERNEL_BUILD_DIR` | `$HOME/wsl2-linux-kernel-src` | Куди клонувати та збирати |
| `JOBS` | `nproc` | Паралельність `make` (при збоях спробуйте `JOBS=2`) |
| `WSL_KERNEL_STRIP_GPU` | `1` | Вимикає **amdgpu / nouveau / radeon** у конфігу — **коротша збірка і менше RAM**; для CAN у WSL зазвичай достатньо. `0` — повна конфігурація Microsoft. |

Скрипт:

- клонує репозиторій (якщо ще немає);
- бере базу **`Microsoft/config-wsl`**;
- за замовчуванням **вимикає важкі GPU DRM-модулі** (`WSL_KERNEL_STRIP_GPU=1`);
- вмикає **`CONFIG_CAN`**, **`CONFIG_CAN_RAW`**, **`CONFIG_CAN_DEV`**, **`CONFIG_CAN_GS_USB`** як модулі;
- збирає **`bzImage`**;
- виконує **`sudo make modules_install`** (модулі для нового `uname -r` після перезапуску WSL);
- копіює **`bzImage`** у `C:\Users\<WindowsUser>\wsl-kernel\bzImage` (ім’я користувача Windows визначається автоматично).

Далі додайте `.wslconfig` (крок 3).

### Збій: `make[1]: ... Makefile:1924: . Error 2` після `LD [M] ... amdgpu.o`

Рядок **`Error 2`** у кінці — загальний; **справжня причина** зазвичай **кілька рядків вище** (`Killed`, `cannot allocate memory`, помилка лінкера).

Часті причини:

1. **Не вистачає RAM** під час лінкування великого модуля **amdgpu** — оновіть скрипт з репозиторію (він за замовчуванням відключає GPU DRM) і перезберіть:
   ```bash
   cd ~/wsl2-linux-kernel-src
   make clean
   cd "/mnt/c/RND/Projects/motor_can_ AK60-6 V3.0 KV80/scripts"
   bash build_wsl_kernel_gs_usb.sh
   ```
2. Якщо знову падає — менше паралелізму:
   ```bash
   JOBS=2 bash build_wsl_kernel_gs_usb.sh
   ```
3. Додайте **swap** у WSL або закрийте зайві програми на Windows.

---

## 3. Ручне підключення ядра в Windows

У файлі **`C:\Users\<ВашWindowsЛогін>\.wslconfig`** (створіть, якщо немає):

```ini
[wsl2]
kernel=C:\Users\<ВашWindowsЛогін>\wsl-kernel\bzImage
```

Шлях має вказувати на **реальний** `bzImage` після збірки. Можна використати подвійні зворотні сліші, як у прикладі скрипта після збірки.

Потім у **PowerShell** (Windows):

```powershell
wsl --shutdown
```

Відкрийте WSL знову і перевірте:

```bash
uname -r
sudo modprobe gs_usb
ip link show can0
```

Після **usbipd attach** і підняття інтерфейсу:

```bash
sudo ip link set can0 up type can bitrate 1000000
```

---

## 4. Якщо WSL не стартує

1. Відредагуйте `.wslconfig` — **приберіть** рядок `kernel=...` або закоментуйте секцію.
2. `wsl --shutdown`
3. Запустіть WSL знову (повернеться стандартне ядро Microsoft).

---

## 5. Оновлення ядра Microsoft

Після `wsl --update` версія WSL може очікувати інше ядро. Можливо знадобиться **перезібрати** з нової гілки репозиторію або тимчасово вимкнути кастомне ядро.

---

## Посилання

- Репозиторій: [microsoft/WSL2-Linux-Kernel](https://github.com/microsoft/WSL2-Linux-Kernel)
- Загальні ідеї кастомного ядра WSL: [WSL на Microsoft Learn](https://learn.microsoft.com/en-us/windows/wsl/)
