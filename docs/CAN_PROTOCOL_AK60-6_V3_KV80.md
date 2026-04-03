# CAN-протокол CubeMars AK60-6 V3.0 KV80

Документ зібрано з референсного прикладу CubeMars для серії AK V3.0 ([`arduino-demo-for-ak-3-0-series-motor/AK-V3.ino`](../arduino-demo-for-ak-3-0-series-motor/AK-V3.ino)) та з офіційних джерел CubeMars. Деталі меж параметрів для конкретної ревізії прошивки потрібно звіряти з PDF-мануалом.

---

## 1. Офіційні джерела CubeMars

| Ресурс | Посилання |
|--------|-----------|
| Техпідтримка та завантаження (мануали, CubeMars Tool, демо CAN/UART) | [Technical Support and Download](https://www.cubemars.com/article.php?id=261) |
| **AK Series Module Product Manual v3.0.1** (PDF) | Локально: [vendor/cubemars/AK_Series_Module_Product_Manual_v3.0.1.pdf](vendor/cubemars/AK_Series_Module_Product_Manual_v3.0.1.pdf) · оригінал: [1734428582786471.pdf](https://www.cubemars.com/images/file/20241217/1734428582786471.pdf) |
| AK Series Module Driver Manual 1.0.7 (PDF) | Локально: [vendor/cubemars/AK_Series_Module_Driver_Manual_1.0.7.pdf](vendor/cubemars/AK_Series_Module_Driver_Manual_1.0.7.pdf) · оригінал: [1747899365958473.pdf](https://www.cubemars.com/images/file/20250522/1747899365958473.pdf) |
| Індекс локальних копій | [vendor/cubemars/README.md](vendor/cubemars/README.md) |
| CubeMars Tool для моторів V3.0 | [CubeMars_Tool_V3.2.0.zip](https://img.cubemars.com/products/cubemars-product-parameter/CubeMars_Tool_V3.2.0.zip) |
| Демо CAN/UART для AK (Google Drive) | [посилання зі сторінки підтримки](https://www.cubemars.com/article.php?id=261) |
| Прошивка та параметри **AK60-6-V3.0** | [AK60-6-V3.0-firmware-and-parameters.rar](https://www.cubemars.com/images/file/202601/AK60-6-V3.0-firmware-and-parameters.rar) |
| Драйверна плата V3.0 (огляд продукту) | [Driver board V3.0](https://www.cubemars.com/product/driver-board-v3-0.html) |

**Примітка:** цей Markdown описує кадри так, як у наданому Arduino-демо. Розділи про одиниці виміру телеметрії та коди помилок у PDF можуть уточнювати коефіцієнти — після отримання мануалу варто звірити таблиці з розділу CAN.

**Демо керування по CAN (два мотори, Python):** каталог [`can_demo/`](../can_demo/) — `ak60_can.py`, `demo_two_motors.py`, [`can_demo/README.md`](../can_demo/README.md). У `demo_two_motors.py` за замовчуванням: **motor1 = 104**, **motor2 = 105** (`DEFAULT_MOTOR1_CAN_ID` / `DEFAULT_MOTOR2_CAN_ID`).

---

## 2. Транспорт CAN

| Параметр | Значення (з `AK-V3.ino`) |
|----------|---------------------------|
| Швидкість | **1 Mbit/s** (`CAN_1000KBPS`) |
| Формат | **Extended CAN 2.0B** (29-bit identifier, EFF) |
| DLC | до **8** байт даних |
| Endianness полів | **Big-endian** для багатобайтових цілих (`buffer_append_int32` тощо) |

### Ініціалізаційний кадр (у демо)

Після ініціалізації контролера відправляється **один** розширений кадр:

- **ID:** `0x00000000`
- **DLC:** 8
- **Data:** `AA AA AA AA AA AA AA AA`

Призначення в демо — «прокинути» лінію; для власних тестів залиште поведінку як у референсі, доки не перевірите з мануалом.

---

## 3. Формула розширеного CAN ID (команди до мотора)

Усі команди з демо формують ідентифікатор так:

```text
CAN_EID = controller_id | ((uint32_t)CAN_PACKET_xxx << 8)
```

- **`controller_id`** — 8-бітна адреса приводу на шині (у демо `CAN_ID = 104` → `0x68`).
- **`CAN_PACKET_xxx`** — номер типу команди (див. таблицю нижче).

У логах SocketCAN / `candump` 29-bit ID без прапорця EFF зазвичай показують як одне шістнадцяткове число, наприклад `00000668` для команди з типом `6` і мотором `0x68`.

### Числові коди `CAN_PACKET_*` (як у скомпільованому enum)

У файлі `AK-V3.ino` між `CAN_PACKET_SET_POS_SPD` і `CAN_PACKET_SET_MIT` є зайве ім’я `g`, тому **MIT не 7, а 8**.

| Ім’я | Значення (decimal) | Hex типу |
|------|-------------------|----------|
| `CAN_PACKET_SET_DUTY` | 0 | `0x00` |
| `CAN_PACKET_SET_CURRENT` | 1 | `0x01` |
| `CAN_PACKET_SET_CURRENT_BRAKE` | 2 | `0x02` |
| `CAN_PACKET_SET_RPM` | 3 | `0x03` |
| `CAN_PACKET_SET_POS` | 4 | `0x04` |
| `CAN_PACKET_SET_ORIGIN_HERE` | 5 | `0x05` |
| `CAN_PACKET_SET_POS_SPD` | 6 | `0x06` |
| `g` (помилковий зайвий елемент enum) | 7 | `0x07` |
| `CAN_PACKET_SET_MIT` | **8** | **`0x08`** |

### Приклади EID для `controller_id = 104 (0x68)`

Формула: `EID = 0x68 | (type << 8)`.

| Команда | Обчислення | EID (hex, 29-bit поле) |
|---------|------------|-------------------------|
| SET_DUTY | `0x68 \| (0<<8)` | `0x00000068` |
| SET_CURRENT | `0x68 \| (1<<8)` | `0x00000168` |
| SET_RPM | `0x68 \| (3<<8)` | `0x00000368` |
| SET_POS | `0x68 \| (4<<8)` | `0x00000468` |
| SET_ORIGIN_HERE | `0x68 \| (5<<8)` | `0x00000568` |
| SET_POS_SPD | `0x68 \| (6<<8)` | `0x00000668` |
| SET_MIT | `0x68 \| (8<<8)` | **`0x00000868`** |

---

## 4. Режими «Servo» (команди та payload)

Усі поля нижче — як у `AK-V3.ino`. Одиниці на боці приводу підтвердити за **AK Series Module Product Manual v3.0.1**.

| Тип | Функція в коді | DLC | Формат payload |
|-----|----------------|-----|----------------|
| **Duty** | `comm_can_set_duty` | 4 | `int32` BE: `round(duty * 100000)`; `duty` — частка від повного (у демо 0.1 = 10%) |
| **Current** | `comm_can_set_current` | 4 | `int32` BE: `round(current * 1000)` — струм у **мА** |
| **Current brake** | `comm_can_set_cb` | 4 | `int32` BE: `round(current * 1000)` — струм гальма, мА |
| **RPM** | `comm_can_set_rpm` | 4 | `int32` BE: цільові **об/хв** (ціле) |
| **Position** | `comm_can_set_pos` | 4 | `int32` BE: `round(pos * 10000)` — кут у демо в градусах з масштабом **×10000** |
| **Set origin** | `comm_can_set_origin` | **див. §7** | 1 байт: `set_origin_mode` |
| **Pos + speed** | `comm_can_set_pos_spd` | **див. §7** | 8 байт: `int32` позиція як `pos*10000`, далі два `int16` BE |

---

## 5. Режим MIT (імпеданс / PD + feedforward момент)

### Діапазони (константи в `AK-V3.ino`)

Параметри масштабування для `float_to_uint` / розпакування відповіді на боці ПК:

| Параметр | Min | Max | Біти |
|----------|-----|-----|------|
| Position `p_des` | -12.5 | 12.5 | 16 |
| Velocity `v_des` | -45.0 | 45.0 | 12 |
| Kp | 0 | 500.0 | 12 |
| Kd | 0 | 5.0 | 12 |
| Torque `t_ff` | -18.0 | 18.0 | 12 |

Для **AK60-6 KV80** кінцеві межі в Н·м та рад/с можуть відрізнятися — перевірити PDF і файл параметрів прошивки.

### Пакування 8 байт (`pack_cmd`)

Після обчислення `p_int`, `v_int`, `kp_int`, `kd_int`, `t_int` (цілі після `float_to_uint`):

| Byte | Вміст |
|------|--------|
| `buffer[0]` | `kp_int >> 4` (старші 8 біт Kp) |
| `buffer[1]` | `(kp_int & 0xF) << 4 \| (kd_int >> 8)` |
| `buffer[2]` | `kd_int & 0xFF` |
| `buffer[3]` | `p_int >> 8` |
| `buffer[4]` | `p_int & 0xFF` |
| `buffer[5]` | `v_int >> 4` |
| `buffer[6]` | `(v_int & 0xF) << 4 \| (t_int >> 8)` |
| `buffer[7]` | `t_int & 0xFF` |

CAN ID команди MIT: `controller_id | (8 << 8)` → для ID 104: **`0x00000868`**, DLC **8**.

### Допоміжні функції прийому (розпакування з телеметрії іншого формату)

`uint_to_float(x_int, x_min, x_max, bits)` у демо використовується для зворотного перетворення; аргумент `bits` — кількість біт поля.

---

## 6. Телеметрія від мотора (приклад розбору в демо)

Функція `motor_receive_servo()` очікує кадр з **DLC 8** і розширеним ID, який у демо фільтрується як **`canMsg.can_id == 0x2968`** (після зняття прапорця EFF у коді, як у рядках 288–304).

Розкладка **0x2968** за тією ж схемою `id | (type << 8)`:

- `0x2968 = 0x68 | (0x29 << 8)` → **motor_id = 0x68 (104)**, **тип кадру відповіді = 0x29 (41)**.

Тобто телеметрія «servo» в демо — це **не** той самий номер пакета, що команди; це **окремий код 0x29** у байті типу над адресою мотора.

| Байт | Поле (як у коді) | Масштаб у демо |
|------|------------------|----------------|
| 0–1 | Позиція `int16` BE | `motor_pos = pos_int * 0.1` |
| 2–3 | Швидкість `int16` BE | `motor_spd = spd_int * 10.0` |
| 4–5 | Струм `int16` BE | `motor_cur = cur_int * 0.01` (А) |
| 6 | Температура | `int8`-подібне значення |
| 7 | Код помилки / статус | `error` |

Фізичні одиниці позиції та швидкості на виході редуктора — уточнити за мануалом v3.0.1.

---

## 7. Відомі проблеми референсного `AK-V3.ino`

Ці моменти варто виправити у власних демо або враховувати при тестах.

1. **Enum `g` (значення 7)** між `CAN_PACKET_SET_POS_SPD` і `CAN_PACKET_SET_MIT` зсуває **`CAN_PACKET_SET_MIT` на 8**. Будь-який код, що припускає MIT = 7, буде хибним.

2. **`comm_can_set_origin`:** у виклику `comm_can_transmit_eid(..., &buffer, send_index)` змінна **`send_index` лишається 0**, тобто передається **DLC 0**, хоча потрібен **1 байт**. Слід передавати довжину **1**.

3. **`comm_can_set_pos_spd`:**  
   - використовуються **два індекси** (`send_index` і `send_index1`); другий виклик `buffer_append_int16` передає **`spd / 10.0` та `RPA / 10.0` як float у параметр `int16`** — некоректне перетворення типів;  
   - у `comm_can_transmit_eid` передається **`send_index1` як довжина** замість очікуваних **8** байт.

4. **`switch (6)` у `down()`:** завжди виконується гілка для значення **6** (`CAN_PACKET_SET_POS_SPD`), а не вибір режиму за змінною. Для демо режимів потрібен реальний `switch` по режиму або окремі виклики.

5. **`loop()` викликає `down()` без затримки** — кадри можуть заливати шину; для тестів додати `delay` або відправляти з обмеженою частотою.

---

## 8. Хост UCAN + `gs_usb` (SocketCAN)

Плата [FYSETC UCAN](https://wiki.fysetc.com/docs/UCAN) (прошивка candleLight) з драйвером **`gs_usb`** підходить для цієї шини: **CAN 2.0A/B**, до **1 Mbit/s**, розширені кадри.

Типові кроки на Linux після підключення USB:

```bash
sudo ip link set can0 up type can bitrate 1000000
```

Перевірка трафіку:

```bash
candump can0
```

Узгодіть **термінацію** (на UCAN за замовчуванням дві **59 Ω**; на короткій шині з другим термінатором на моторі можлива надмірна навантаження — див. схему в [wiki UCAN](https://wiki.fysetc.com/docs/UCAN)). Забезпечте спільну **GND** з силовою частиною згідно з мануалом CubeMars.

На Windows використовуйте підтримуваний `python-can` бекенд, окремі утиліти або WSL2 з passthrough USB — обмеження зазвичай в ОС, не в протоколі CAN.

---

## 9. Матриця міні-демо для перевірки базових режимів

Порядок: спочатку живлення та механічний стоп, мінімальні команди, лог `candump` / аналог.

| № | Режим | Мета тесту | Параметри (орієнтир) |
|---|--------|------------|----------------------|
| 0 | Init | Перевірка шини після увімкнення | Кадр `ID 0`, data `AA…` як у демо |
| 1 | SET_DUTY | Напрямок і відгук | Дуже малий duty (наприклад 0.01–0.05 у логіці `*100000`), короткий імпульс |
| 2 | SET_CURRENT | Контур струму | Малий струм (мА), обмежений час |
| 3 | SET_CURRENT_BRAKE | Гальмування струмом | Малий струм гальма |
| 4 | SET_RPM | Знак і стабілізація швидкості | Низькі об/хв, потім зміна знаку |
| 5 | SET_POS | Позиційне утримання | Невеликий кут (градуси через `*10000`) |
| 6 | SET_ORIGIN_HERE | Калібрування нуля | Режим `0` або значення з мануалу; **після виправлення DLC** |
| 7 | SET_POS_SPD | Профіль позиція + швидкість | Після виправлення функції — малі кут і обмеження spd/RPA |
| 8 | MIT | Імпеданс / τ_ff | Спочатку `kp=kd=0`, малий `t_ff`; потім малі Kp/Kd |

Для кожного пункту: записати очікуваний **EID**, **DLC**, перші байти payload у hex і відповідь з **ID типу 0x29** на мотор **0x68**, якщо прошивка надсилає телеметрію в цьому форматі.

---

## 10. Висновок

- Транспорт: **1 Mbps**, **EFF**, команди **`motor_id \| (packet_type << 8)`**, MIT має тип **8** (не 7) через enum у демо.
- Офіційна специфікація та межі для **AK60-6 V3.0 KV80**: PDF [v3.0.1](https://www.cubemars.com/images/file/20241217/1734428582786471.pdf) та параметри [AK60-6-V3.0](https://www.cubemars.com/images/file/202601/AK60-6-V3.0-firmware-and-parameters.rar).
- Референсний `.ino` придатний як орієнтир по кадрах, але містить **помилки** в `SET_ORIGIN`, `SET_POS_SPD` та демо-`switch`; власний код краще писати з виправленими enum і довжинами кадрів.
