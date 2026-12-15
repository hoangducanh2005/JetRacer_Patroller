# Audit hệ thống JetRacer

> Ngày: 2026-12-15 · Chỉ đọc: không sửa code, không đổi cấu hình, không gửi lệnh cho robot trong lúc audit.
> Bản tiếng Việt, làm trước theo yêu cầu. Tài liệu khác trong `docs/` dùng tiếng Anh.
> Báo cáo ghi lại hiện trạng lúc audit. `patroller_patrol` và cấu hình `navfn` được đưa vào git ngay sau đó, trong cùng PR với báo cáo này.

## 1. Tóm tắt

**Xe đã biết tự đi từ A đến B và đi qua nhiều điểm, nhưng phải có người đi cạnh. Xe chưa tự đi tuần và chưa biết nhận diện bàn có người.**

| Câu hỏi | Trả lời |
|---|---|
| Vẽ được bản đồ chưa? | ✅ Rồi, bằng LiDAR (cảm biến quét laser 360°) |
| Biết mình đang ở đâu không? | ⚠️ Có, nhưng lạc dần khi đi xa |
| Tự đi A → B, né vật cản? | ⚠️ Được, quãng ngắn ổn định, quãng dài chưa |
| Tự đi qua nhiều điểm? | ⚠️ Ngày 15/12 đi được 8/11 điểm, khoảng 35/44 m |
| Nhận diện bàn có người bằng camera/AI? | ❌ Chưa có. Robot có sẵn công cụ AI của NVIDIA nhưng chưa dùng cho việc này |
| Tự đi tuần và ghi kết quả từng bàn? | ❌ Chưa có, mới định nghĩa xong message |

**Ba việc cản trở nhiều nhất:**

1. **Xe lạc vị trí dần.** Đây là lý do cả hai lần dừng trong lần chạy dài nhất.
2. **LiDAR có lúc treo** mà không có gì ở mức hệ thống phát hiện và khởi động lại.
3. **Code đang chạy trên robot không nằm trên `main`.** Nó rải ở một nhánh chưa merge, một package chưa commit và một file cấu hình chỉ có trên robot.

## 2. Cách kiểm chứng

| Ký hiệu | Bằng chứng | Nguồn |
|---|---|---|
| **[C]** | Mã nguồn | `waveshare/jetracer_ros` đúng commit `af5355f` mà robot dùng; các gói ROS Melodic (`navigation`, `robot_pose_ekf`, `teb_local_planner` 0.8.4); các nhánh của repo này |
| **[F]** | Cấu hình | File launch và YAML chép từ robot. Đã so sánh: giống hệt bản gốc, chỉ thêm `joy.launch` của nhóm |
| **[R]** | Chạy thật | Số đo trên robot ngày 8–15/12 và các bản ghi `~/patroller_tmp/*.csv` |
| **[?]** | Chưa xác minh | Liệt kê ở mục 9 |

- **Đã kiểm tra trực tiếp trên robot ngày 15/12:** file code, gói đã cài, phiên bản, dịch vụ nền và log của lần chạy dài nhất.
- **Giới hạn:** lúc kiểm tra, robot vừa khởi động và chưa bật ROS. Tần suất và tải CPU lấy từ các phiên ngày 8–15/12, không đo lại.

## 3. Kiến trúc tổng quan

Hệ thống chạy ROS 1 Melodic (bộ khung phần mềm cho robot, trong đó mỗi chương trình nhỏ gọi là một *node* và trao đổi dữ liệu qua các *topic*, tức kênh tin nhắn) trên Jetson Nano 4GB.

```mermaid
flowchart LR
    subgraph HW["Phần cứng"]
        LID["LiDAR RPLIDAR A1"]
        MCU["Mạch RP2040<br/>động cơ, servo lái,<br/>encoder, IMU"]
        CAM["Camera CSI IMX219"]
    end
    subgraph DRV["Driver"]
        RPL["rplidarNode"]
        JET["jetracer"]
        GSC["gscam"]
    end
    subgraph LOC["Định vị"]
        EKF["robot_pose_ekf<br/>(EKF)"]
        AMCL["amcl<br/>(particle filter)"]
        MAP["map_server<br/>(map đã lưu)"]
    end
    subgraph NAV["Điều hướng: move_base"]
        GP["Tìm đường dài<br/>navfn hoặc GlobalPlanner"]
        LP["Lái và né vật cản<br/>TEB"]
    end
    ROUTE["run_route.py<br/>danh sách điểm + chốt an toàn"]
    AI["Nhận diện bàn có người<br/>CHƯA CÓ"]

    LID --> RPL -- "/scan" --> AMCL
    MCU <--> JET
    JET -- "/odom_raw, /imu" --> EKF
    EKF -- "TF odom → base" --> AMCL
    MAP -- "/map" --> AMCL
    MAP -- "/map" --> GP
    AMCL -- "TF map → odom" --> GP
    RPL -- "/scan" --> LP
    JET -- "/odom_raw (tốc độ)" --> LP
    ROUTE -- "từng điểm đến" --> GP --> LP -- "/cmd_vel" --> JET
    CAM --> GSC -. "/csi_cam_0/image_raw" .-> AI
    style AI stroke-dasharray: 5 5
```

Khi vẽ map, `slam_gmapping` thay cho `map_server` + `amcl` + `move_base`, và xe được lái bằng tay cầm.

## 4. Phân tích từng phần

### 4.1 Cảm biến

| Cảm biến | Node | Dữ liệu ra | Tần suất đo được [R] | Nhận xét |
|---|---|---|---|---|
| **LiDAR** RPLIDAR A1 | `rplidarNode` | `/scan` | 8 Hz (lần/giây) | Quét ở độ cao 0,1 m nên chỉ thấy chân bàn, chân ghế |
| **IMU** (cảm biến xoay và gia tốc) | `jetracer` | `/imu` | 50 Hz | Hệ thống chỉ dùng góc xoay ngang (yaw) |
| **Encoder** (đếm vòng bánh xe) | `jetracer` | `/odom_raw` | 50 Hz | Quãng đường và góc được tính sẵn trong mạch RP2040 |
| **Camera** IMX219 | `gscam` | `/csi_cam_0/image_raw` | Đặt 20 Hz [F], chưa đo | Chưa có node nào dùng hình |

**Điểm cần biết:**

- **LiDAR treo [R]:** ngày 11/12, node vẫn sống nhưng ngừng gửi dữ liệu 13 phút. Ngày 15/12, node tự thoát lúc khởi động.
- **LiDAR thấy ghế nhỏ hơn thật [R]:** hụt khoảng 25–30 cm quanh chân ghế. Xe từng đâm ghế vì lý do này. Có 9 góc hẹp luôn bị che.
- **IMU báo xoay giả [R]:** ngày 11/12, xe đứng yên mà IMU báo xoay 38°/giây. Tắt bật lại nguồn khi xe đứng yên thì hết.
- **Encoder đo quãng đường thì dùng được, đo hướng thì không [R]:** so với con quay của IMU, hướng tính từ bánh xe sai khoảng 4–30° trên mỗi mét (15 bản ghi). Cần kiểm tra lại hiệu chuẩn hai bánh sau.
- **Hiệu chuẩn camera đáng ngờ [F]:** file của vendor dùng mô hình méo ảnh `plumb_bob` (dành cho ống kính thường), trong khi ống kính ghi góc nhìn 160°. Hai tiêu cự cũng lệch nhau nhiều (400 và 533). Cần hiệu chuẩn lại trước khi chiếu vị trí bàn lên ảnh.

### 4.2 Vẽ bản đồ (SLAM: vừa đi vừa vẽ bản đồ, vừa tự định vị trên đó)

- **Đang dùng: gmapping.** Thuật toán lọc hạt (particle filter): giữ nhiều "giả thuyết bản đồ" cùng lúc, giả thuyết nào khớp tia quét nhất thì được giữ lại. [F][R]
- Cấu hình ở `patroller_bringup/config/gmapping.yaml`: 60 hạt, ô vuông 5 cm, tầm quét dùng 8 m.
- Map chính `office_v1` đã phủ cả văn phòng.
- **Hạn chế [R]:** ngày 14/12, sau khoảng 40 phút vẽ, vị trí bị văng đi 63 m trong khi bánh xe chỉ đo được 21 m, map hỏng. Chưa rõ nguyên nhân.
- **Đã cài sẵn nhưng chưa dùng:** Hector 0.4.1, Karto 0.8.1, Cartographer 1.0.0 (ba thuật toán SLAM khác), kèm file launch của vendor. [R]

### 4.3 Định vị

Định vị có hai tầng:

**Tầng 1: EKF** (bộ lọc Kalman mở rộng, trộn nhiều cảm biến để ra một ước lượng) – gói `robot_pose_ekf` [C]

- Trộn quãng đường từ bánh xe và **góc yaw** từ IMU. Vận tốc xoay và gia tốc của IMU **không** được dùng.
- **Hướng của xe gần như chỉ dựa vào IMU.** Driver khai báo sai số góc của bánh xe rất lớn (`1e3`) và của IMU rất nhỏ (`0.05`) (`jetracer.cpp:264`, `:313`). Bản ghi thật xác nhận: góc sau EKF trùng với góc từ con quay, chênh không quá 2°. Cách này đúng vì hướng từ bánh xe không đáng tin, nhưng khi IMU báo sai thì không có gì dự phòng.
- **`/odom` không có tốc độ:** `odom_ekf.py` chỉ chép vị trí, phần tốc độ luôn bằng 0. Nhóm đã tránh bằng cách cho TEB đọc `/odom_raw`.

**Tầng 2: AMCL** (định vị bằng cách so tia LiDAR với map đã lưu; cũng là lọc hạt, 2000–5000 hạt) [C][F]

- **Chức năng tự tìm lại vị trí khi lạc đang tắt:** `recovery_alpha_slow` và `recovery_alpha_fast` bằng 0 (`amcl.launch:37-38`).
- Chỉ dùng tia quét trong 6 m và 60 tia mỗi lần, nên ở khu trống có ít tường để đối chiếu.
- Coi việc xoay là kém tin cậy (`odom_alpha2..4 = 0.8`), nên càng rẽ nhiều càng phân vân.
- Vị trí xuất phát `Start` đã được đo và đặt sẵn trong `config/amcl.yaml` (nhánh `feat/robot-nav-settings`).

| Tình huống [R] | Kết quả |
|---|---|
| Đứng tại `Start` (3 lần, 14/12) | ✅ Sai 4–6 cm |
| Sau khoảng 17 m (15/12) | ⚠️ Lệch thật 26 cm. Đứng yên quét lại thì còn khoảng 6 cm |
| Sau khoảng 35 m (15/12) | ❌ Độ phân vân lên 52 cm, xe tự dừng |

### 4.4 Điều hướng (`move_base`)

| Phần | Đang dùng | Ghi chú |
|---|---|---|
| **Global planner** (tìm đường dài trên map) | Mặc định `GlobalPlanner`: thuật toán Dijkstra, lấy đường theo độ dốc [C] | Có lỗi `NO PATH!` [R] và vẽ đường gãy khúc |
| | Lần chạy 15/12: `navfn` | Không gặp lỗi trên. Đường thẳng hơn khoảng 3,6 lần khi đo trên map |
| **Local planner** (lái từng đoạn ngắn) | TEB (tối ưu quỹ đạo theo thời gian, hợp với xe không quay tại chỗ được) | Tốc độ tối đa 0,225 m/s, tính lại 3 lần/giây |
| **Costmap** (bản đồ chi phí: ô càng gần vật cản càng "đắt") | Map tĩnh + vật cản LiDAR thấy trong 3 m + vùng đệm 0,6 m | Bản cục bộ không có vùng đệm, TEB tự giữ khoảng cách 0,25 m |
| **Né vật cản** | Costmap + TEB | Chỉ thấy vật ở độ cao 0,1 m. Không thấy kính |
| **Tự gỡ kẹt** | Xoá vật cản cũ rồi tìm đường lại | Xoay tại chỗ đã tắt, đúng với xe này |

- **Xe vẫn lắc trái–phải nhẹ [R]:** khoảng 2–3 lần đổi hướng mỗi 10 lệnh. Từ lúc ra lệnh đến lúc xe xoay mất khoảng 0,3 giây, có thể là một nguyên nhân (chưa chứng minh).
- **Cửa kính không có trên map [R]:** LiDAR nhìn xuyên qua.

### 4.5 Điều khiển

```mermaid
flowchart LR
    A["/cmd_vel<br/>tốc độ + góc lái"] --> B["Node jetracer<br/>gửi 50 lần/giây qua cổng serial"]
    B --> C["Mạch RP2040<br/>PID động cơ + servo lái"]
    C --> D["Động cơ và bánh lái"]
```

- **Xe kiểu Ackermann** (lái bằng bánh trước như ô tô, không quay tại chỗ được). Chiều dài cơ sở 0,24 m, bán kính quay tối thiểu 0,5 m, được khai báo trong cấu hình TEB [F].
- **Lệnh `angular.z` là góc lái, không phải tốc độ xoay [R].** Kiểm chứng trên hơn 6.000 mẫu lái thật: tốc độ xoay tăng theo vận tốc và đổi dấu khi lùi. Xe rẽ nhiều hơn lệnh khoảng 15%.
- **PID** (bộ điều khiển giữ bánh quay đúng tốc độ): ROS chỉ gửi tham số `kp=350, ki=120, kd=0` (`cfg/jetracer.cfg`). Vòng PID chạy trong mạch RP2040, không có mã nguồn để kiểm tra **[?]**.
- **Hiệu chuẩn servo lái:** 4 hệ số của một đa thức bậc 3 được gửi xuống mạch khi khởi động.
- **Tự ngắt:** không nhận được lệnh trong 1 giây thì tốc độ về 0 (`jetracer.cpp:391`). Đây là lớp an toàn tốt.
- **Tốn CPU:** vòng lặp chính không có lệnh nghỉ (`jetracer.cpp:385-401`) nên chiếm khoảng 95–100% một nhân CPU [C][R].
- **Dòng code lạ:** `y = msg.linear.x` (`jetracer.cpp:136`) gửi vận tốc ngang bằng vận tốc tiến. Chưa rõ firmware có dùng không **[?]**.

### 4.6 Nhận diện (Perception)

**Chưa có phần nhận diện bàn có người.** Robot có công cụ AI cài sẵn, nhưng chưa phần nào nối với ROS.

| Có trên robot [R] | Là gì | Tình trạng |
|---|---|---|
| `~/jetracer` (NVIDIA) | Bài mẫu cho xe bám đường bằng camera: mạng ResNet-18 đoán điểm cần lái tới | 🟡 Chưa chạy lần nào, chưa có model đã huấn luyện |
| PyTorch 1.6, TensorFlow 1.15, TensorRT 7.1.3, `torch2trt` | Thư viện chạy AI trên Jetson | 🟡 Đã cài. Đủ nền để thử bộ phát hiện người (E3) |
| OpenCV 4.1.1, `cv_bridge`, `image_proc` | Xử lý ảnh, chuyển ảnh giữa ROS và OpenCV | 🟡 Đã cài, chưa dùng |
| `jetson-inference` | Bộ phát hiện vật thể mà ARCHITECTURE dự kiến dùng | ❌ Chưa cài |

- **Bài mẫu của NVIDIA không hợp với khung xe này:** code điều khiển bánh xe qua mạch PCA9685 (giao tiếp I2C), còn xe này dùng RP2040 qua cổng serial. Có thể dùng lại phần AI, không dùng lại phần lái.
- **`ai_server` (PR #4, chưa merge) mới là bản giả lập (stub):** trả lời cố định hoặc ngẫu nhiên, chưa có model thật.
- **`patroller_perception`** (nhánh `feat/robot-perception`, đẩy lên chiều 15/12): khung ban đầu để chụp và lưu ảnh. Chưa có trên robot, chưa gọi AI.
- **Camera trên ROS:** có driver, file hiệu chuẩn của vendor và vị trí lắp trên xe (`camera_tf.launch`). Chưa node nào đọc hình.
- Vendor có script giọng nói, không liên quan dự án. `tts.launch` có khoá API ghi thẳng trong file công khai, không nên dùng.

### 4.7 Kiến trúc ROS

**Cây TF** (quan hệ vị trí giữa các bộ phận) [R]:

```mermaid
flowchart TD
    M["map<br/>bản đồ"] -- "amcl (hoặc gmapping khi vẽ map)" --> O["odom<br/>điểm bắt đầu đếm bánh xe"]
    O -- "robot_pose_ekf" --> B["base_footprint<br/>thân xe"]
    B -- "cố định, quay 180°" --> L["laser_frame<br/>LiDAR"]
    B -- "cố định" --> I["base_imu_link<br/>IMU"]
    B -- "cố định, nhánh nav-settings" --> C["csi_cam_0_link<br/>camera"]
```

**Topic chính:**

| Topic | Nội dung | Gửi | Nhận | Tần suất [R] |
|---|---|---|---|---|
| `/scan` | Tia quét LiDAR | `rplidarNode` | `amcl`, `move_base`, gmapping | 8 Hz |
| `/odom_raw` | Vị trí và tốc độ từ bánh xe | `jetracer` | EKF, TEB | 50 Hz |
| `/imu` | Dữ liệu IMU | `jetracer` | EKF | 50 Hz |
| `/odom` | Vị trí sau EKF, tốc độ luôn 0 | `odom_ekf_node` | Hiển thị | khoảng 24 Hz |
| `/map` | Bản đồ, khoảng 4 MB mỗi lần | `map_server` / gmapping | `amcl`, `move_base`, RViz | 0,3 Hz khi vẽ map |
| `/amcl_pose` | Vị trí và độ phân vân | `amcl` | `run_route.py`, RViz | Sau mỗi khoảng 0,2 m |
| `/cmd_vel` | Lệnh lái | `move_base` **hoặc** tay cầm | `jetracer` | khoảng 3 Hz / 20 Hz |

- **Service** (gọi một lần, có trả lời): `/move_base/make_plan` (thử tìm đường), `/move_base/clear_costmaps` (xoá vật cản cũ), `/request_nomotion_update` (định vị lại khi đứng yên).
- **Action** (việc kéo dài, theo dõi và huỷ được): `move_base`, dùng để gửi điểm đến.
- **`/patroller/*`:** mới có định nghĩa trong `patroller_msgs`. Chưa node nào dùng.
- **Tay cầm và `move_base` cùng gửi `/cmd_vel`** mà không có bộ phân quyền (gói `twist_mux` chưa được cài [R]). Vì vậy tay cầm phải tắt khi xe tự chạy, và người đi cạnh không có phanh tay cầm.

### 4.8 Code trên robot so với git [R]

| Package trên robot | So với git |
|---|---|
| `jetracer_ros` (vendor) | Đúng commit `af5355f`. Nhóm thêm `joy.launch`, `teleop_joy.py` và một map cũ ngày 8/12, không nằm trong git nào |
| `patroller_bringup` | Launch và cấu hình trùng nhánh `feat/robot-nav-settings`. **Không trùng `main`.** Thiếu `rviz/` và `ros_dev_pc.sh` (chỉ dùng trên máy tính) |
| `patroller_msgs` | Nội dung trùng `main`, nhưng xuống dòng kiểu Windows (CRLF): file được chép từ máy Windows thay vì `git pull` |
| `patroller_patrol` | Trùng bản trên máy tính, **chưa commit** |
| `~/move_base_navfn.yaml` | **Chỉ có trên robot** |

- **Dịch vụ nền đang chạy:** `chrony` (đồng bộ giờ) ✅. Có thêm dịch vụ truy cập từ xa cài sẵn, nên tắt nếu không dùng.
- **Tài nguyên khi chưa bật ROS:** RAM trống khoảng 2,7 GB, ổ đĩa còn 34 GB.

## 5. Bảng tổng hợp

Trạng thái: 🟢 đang hoạt động · 🟡 đã có, chưa dùng hoặc chưa ổn định · 🔴 chưa triển khai

| Chức năng | Thuật toán | File / Package | Trạng thái | Hạn chế |
|---|---|---|---|---|
| Đọc LiDAR | – | `rplidar_ros` | 🟢 | Có lúc treo, không tự phục hồi |
| Đọc IMU, encoder | Tính trong RP2040 | `jetracer.cpp` | 🟢 | Firmware không kiểm tra được |
| Đọc camera | – | `gscam`, `csi_camera.launch` | 🟡 | Chưa ai dùng hình, hiệu chuẩn đáng ngờ |
| Vẽ map | gmapping (lọc hạt) | `patroller_bringup/mapping.launch` | 🟢 | Từng hỏng khi vẽ lâu |
| Vẽ map cách khác | Hector, Karto, Cartographer | `jetracer/launch/` | 🟡 | Đã cài, chưa dùng |
| Trộn cảm biến | EKF | `robot_pose_ekf` | 🟢 | Hướng phụ thuộc gần như hoàn toàn vào IMU |
| Định vị trên map | AMCL (lọc hạt) | `amcl`, `localization.launch` | 🟡 | Lạc dần khi đi xa, tự tìm lại đang tắt |
| Tìm đường dài | Dijkstra (`GlobalPlanner`) / `navfn` | `move_base` | 🟢 | Bản mặc định có lỗi `NO PATH!` |
| Lái và né vật cản | TEB | `move_base.yaml` | 🟢 | Lắc nhẹ, không thấy hết ghế và kính |
| Điều khiển động cơ | PID trong RP2040 | `jetracer.cpp`, `jetracer.cfg` | 🟢 | Chiếm gần hết một nhân CPU |
| Lái tay cầm | – | `teleop_joy.py` | 🟢 | File nằm trong thư mục vendor, không có trong git |
| Đi qua nhiều điểm (vendor) | Lặp vô hạn các điểm bấm trên RViz | `multipoint_nav.py` | 🟡 | Luôn đặt hướng 0°, không hợp với xe này |
| Đi qua nhiều điểm (của nhóm) | Gửi lần lượt + chốt an toàn | `patroller_patrol/run_route.py` | 🟡 | Mới chạy thật 1 lần, 8/11 điểm |
| Lọc tia LiDAR | Cắt theo góc và khoảng cách | `laser_filter.py` | 🟡 | Không node nào đọc kết quả |
| Bám đường bằng camera | ResNet-18 | `~/jetracer` (NVIDIA) | 🟡 | Chưa có model, phần lái không hợp khung xe |
| Điều phối đi tuần | – | `patroller_patrol` (dự kiến) | 🔴 | Mới có message |
| Nhận diện bàn có người | VLM (dự kiến) | `ai_server` PR #4 | 🔴 | Mới là bản giả lập |
| Chụp và gửi ảnh | – | `patroller_perception`, nhánh `feat/robot-perception` | 🔴 | Mới có khung code chụp ảnh trên nhánh, chưa cài lên robot |
| Bản đồ trạng thái bàn | – | `patroller_semantic_map` (dự kiến) | 🔴 | – |
| Backend và web | – | Giai đoạn B | 🔴 | Đúng kế hoạch, chưa tới lượt |

## 6. Đánh giá khả năng tự hành

### 6.1 Đi từ A đến B: **chạy được, cần người giám sát**

| Quãng [R] | Kết quả |
|---|---|
| Khoảng 2 m | ✅ 8–14 giây, lệch 6–7 cm |
| Khoảng 6 m, có ghế | ✅ 35 giây, lệch 5 cm, không chạm ghế |
| Khoảng 11 m, rồi quay về | ⚠️ Đi được, lượt về bị kẹt, phải can thiệp |

### 6.2 Đi qua nhiều điểm: **mới ở mức thử nghiệm**

- **Mô phỏng:** ✅ 11/11 điểm, kể cả khi có 3 vật cản lạ.
- **Chạy thật 15/12, tuyến 44 m:** ⚠️ 8/11 điểm, khoảng 35 m. Xe tự dừng hai lần vì không chắc vị trí.
- **Né người có thể đã góp phần:** có người đưa chân chặn xe trong lần chạy này. Bản ghi cho thấy cả hai lần dừng đều đến ngay sau lúc xe bẻ lái mạnh: lần đầu hướng xe đảo qua lại gần 80° trong 10 giây, lần hai xe vừa phải lùi. Chưa đủ để kết luận đó là nguyên nhân.
- **`navfn` chạy sạch:** log của lần chạy này không có lỗi hay cảnh báo nào.
- **Chốt an toàn hoạt động đúng:** ở lần dừng đầu, xe lệch thật 26 cm.
- **Chưa đạt** tiêu chí của PRD: 3 vòng liên tiếp không va chạm, không ai giúp.

### 6.3 Mức sẵn sàng

| Yêu cầu để tự hành không cần người | Hiện tại |
|---|---|
| Giữ đúng vị trí trên cả tuyến | ❌ |
| Né người và bàn ghế đáng tin cậy | ⚠️ Không thấy hết ghế, không thấy kính |
| Tự xử lý khi cảm biến hỏng | ⚠️ `run_route.py` biết dừng, chưa biết phục hồi |
| Dừng khẩn cấp không phụ thuộc Wi-Fi | ❌ Ngày 15/12 mất mạng khi xe đang chạy |
| Cùng một bản code trên robot và trong git | ❌ |

## 7. Còn thiếu gì, nên làm theo thứ tự nào

| # | Việc | Vì sao | Mức độ |
|---|---|---|---|
| 1 | **Tự định vị lại khi phân vân:** dừng, quét lại, khớp map thì đi tiếp | Nguyên nhân của cả hai lần dừng. Làm tay một lần đã hiệu quả | Chặn |
| 2 | **Đưa code về một chỗ:** merge `feat/robot-nav-settings`, commit `patroller_patrol`, đưa cấu hình `navfn` và `teleop_joy.py` vào git | Deploy `main` bằng `rsync --delete` lúc này sẽ xoá mất file tự hành trên robot | Chặn |
| 3 | **Theo dõi và tự khởi động lại LiDAR** | LiDAR treo thì xe mù | Chặn |
| 4 | **Nút dừng khẩn không qua Wi-Fi:** cho tay cầm quyền ưu tiên hơn `move_base`, ví dụ bằng `twist_mux` | Hiện chỉ có cách nhấc xe lên | Chặn |
| 5 | Tinh chỉnh AMCL: tầm quét, số tia, độ tin vào bánh xe | Giảm lạc từ gốc | Nên làm |
| 6 | Vẽ lại map khi văn phòng ở trạng thái hiện tại, vẽ thêm cửa kính thành tường | Đồ đạc đã đổi so với ngày 9/12 | Nên làm |
| 7 | Viết phần điều phối đi tuần theo `API-CONTRACTS.md` | Bước chính của Phase 2 | Theo kế hoạch |
| 8 | Hiệu chuẩn lại camera, viết phần chụp ảnh, chọn model AI | Phase 3 | Theo kế hoạch |

## 8. Kết luận

- **Nền tảng đủ tốt:** cảm biến, vẽ map, định vị, tìm đường, lái và né vật cản đều đã có và đã chạy thật.
- **Điểm yếu là độ bền, không phải thiếu thuật toán.** Xe đi gần thì ổn, đi xa thì lạc dần.
- **Bốn việc đầu ở mục 7** là điều kiện cần trước khi cho xe chạy mà không có người đi cạnh.

## 9. Đã và chưa xác minh

**Đã kiểm tra trên robot ngày 15/12:**

- [x] Hector, Karto, Cartographer: đã cài
- [x] Bản ghi của lần chạy 8/11 điểm: xem mục 6.2
- [x] Code trên robot so với git: xem mục 4.8
- [x] Phần mềm AI có sẵn: xem mục 4.6

**Còn lại:**

- [ ] Tải CPU/RAM và tần suất camera khi bật cùng lúc điều hướng và camera. Phải khởi động ROS nên không làm trong audit này
- [ ] `cv_bridge` có chạy được với OpenCV 4.1.1 không. Hai bên có thể được build với phiên bản khác nhau
- [ ] Firmware RP2040: vòng PID, cách tính quãng đường, vì sao hướng từ bánh xe sai. Không có mã nguồn
- [ ] Chất lượng hiệu chuẩn camera: cần chụp bảng caro để đo
