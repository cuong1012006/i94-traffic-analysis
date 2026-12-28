# Phân tích và dự báo lưu lượng giao thông trên cao tốc I-94 bằng học máy

Đồ án phân nhóm ngày theo hình dạng lưu lượng 24 giờ, phát hiện ngày bất thường và dự báo mức lưu lượng giờ kế tiếp. Web có ba màn hình **Tổng quan**, **Dự báo** và **Đánh giá**. [Bản web đã triển khai trên Render](https://i94-traffic-ml.onrender.com/)

## Dữ liệu

**Metro Interstate Traffic Volume** do John Hogue công bố năm 2019 tại UCI Machine Learning Repository. Dữ liệu ghi lưu lượng theo giờ trên I-94 hướng tây tại trạm MnDOT ATR 301, giữa Minneapolis và St. Paul, Minnesota. Tệp gốc có 48.204 dòng, từ 02/10/2012 đến 30/09/2018. Dữ liệu được phân phối theo giấy phép **CC BY 4.0**. [Bộ dữ liệu và trích dẫn UCI](https://doi.org/10.24432/C5X60B) · [Điều khoản CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)

Tệp [Metro_Interstate_Traffic_Volume.csv](data/raw/Metro_Interstate_Traffic_Volume.csv) giữ dữ liệu gốc. CSV theo giờ đã làm sạch, bảng ngày và bảng mẫu dự báo được sinh vào `data/processed/`.

## Cấu trúc

| Thư mục | Nội dung |
| --- | --- |
| `data/raw/` | CSV gốc |
| `data/processed/` | Dữ liệu được tái tạo bằng mã |
| `notebooks/` | EDA, diễn giải và minh họa kết quả |
| `src/` | Làm sạch, tạo đặc trưng, phân nhóm, phát hiện bất thường, phân loại và xuất kết quả |
| `api/` | FastAPI và lệnh chạy web |
| `web/` | HTML, CSS, JavaScript và tài nguyên giao diện |
| `models/` | Gói mô hình đã huấn luyện và dữ liệu cần cho giao diện |
| `reports/` | [Bảng kết quả JSON](reports/results.json) và [các biểu đồ](reports/figures/) |
| `tests/` | Kiểm thử rò rỉ dữ liệu, dự báo và các trang web |

## Cài và chạy

Dùng **Python 3.14**. Mở terminal tại thư mục chứa README này.

### Windows PowerShell

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m src.pipeline
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m api.run_web
```

### macOS hoặc Linux

```sh
python3.14 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m src.pipeline
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python -m api.run_web
```

Lệnh `src.pipeline` chạy lại từ CSV gốc và xuất mô hình, dữ liệu đã xử lý, 10 biểu đồ PNG và `reports/results.json`. Kho đã có `models/i94_bundle.joblib` để chạy API ngay sau khi cài thư viện. Chỉ dùng gói Joblib được tạo từ mã hoặc lấy từ nguồn dự án đáng tin cậy.

Mở [web ở cổng 8000](http://127.0.0.1:8000/) hoặc [tài liệu API](http://127.0.0.1:8000/docs). Dùng `--port 8001` nếu cần đổi cổng. Dùng `--lan` khi muốn thiết bị khác trong cùng mạng truy cập trong thời gian máy chủ đang chạy.

### Notebook

Chạy `python -m jupyterlab` bằng Python trong `.venv`, mở [notebooks/i94_traffic.ipynb](notebooks/i94_traffic.ipynb) và chọn **Run All Cells**. Notebook gọi cùng các mô-đun trong `src/` và xuất lại dữ liệu, mô hình và báo cáo.

### Dự báo với dữ liệu mới

Chọn nhập tay, tệp CSV hoặc tra cứu lịch sử. CSV dùng UTF-8 và cần hai cột `date_time`, `traffic_volume`. Dùng mốc đầu giờ theo giờ địa phương Minnesota. Có thể tải tệp mẫu từ màn hình Dự báo. Web chọn giờ mới nhất trong tệp, tra các mốc trễ theo thời gian thực tế và giữ nguyên các khoảng thiếu. API nạp mô hình đã lưu khi khởi động.

## Phương pháp

- **Làm sạch.** Gộp bản ghi trùng giờ, đánh dấu nhiệt độ 0 K và lượng mưa 9831,3 mm là thiếu, rồi gắn ngày lễ cho cả ngày.
- **Phân nhóm ngày.** Giữ ngày có ít nhất 22 giờ quan sát. Sau khi điền tối đa hai giờ thiếu, chuẩn hóa riêng từng ngày. Thử K-means với K từ 2 đến 8 trên train, đối chiếu elbow, silhouette và hình dạng các cụm.
- **Ngày bất thường.** So khoảng cách đến tâm cụm gần nhất và độ lệch tuyệt đối của tổng lưu lượng so với trung vị train của cụm. Ngày được gắn cờ nếu vượt một trong hai ngưỡng P95 của train. Đối chiếu cờ với ngày lễ và thời tiết để mô tả bối cảnh.
- **Dự báo t+1.** Dùng lưu lượng tại t, t−1, t−2, t−24 và t−168 theo số giờ, thời tiết tại t và đặc trưng lịch của t+1. Ngưỡng P33 và P67, bộ điền giá trị, bộ mã hóa và scaler được fit trên train. Các cột được dự báo, giá trị tương lai và cụm của ngày đang xét nằm ngoài đầu vào.

Train gồm các mốc đích đến hết 2016, validation là năm 2017 và test là phần năm 2018 có trong CSV. Dự báo chỉ tạo nhãn khi có bản ghi đúng tại t+1. Bốn phương pháp được so sánh trên cùng các mốc có đủ đối chiếu tuần trước. Chọn mô hình theo macro-F1 trên validation.

## Kết quả chạy lại

Sau khi gộp 7.629 dòng trùng, còn **40.575 giờ** và **37.986 cặp** có đúng mốc t+1. Phân nhóm dùng **816 ngày train đủ dữ liệu**. Elbow gợi ý K=4, silhouette cao nhất ở K=2 (0,702). Phương án K=2 phân biệt hai kiểu ngày dễ diễn giải. Trên test, **24/271 ngày** được gắn cờ bất thường. [Biểu đồ chọn số cụm](reports/figures/chon_so_cum.png) · [Biểu đồ điểm bất thường](reports/figures/bat_thuong.png)

Hai ngưỡng phân loại học từ train là **2.098** và **4.542 xe/giờ**. Bảng dưới dùng 8.646 mẫu validation và 6.502 mẫu test.

| Phương pháp | Macro-F1 validation | Recall Cao validation | Macro-F1 test | Recall Cao test |
| --- | ---: | ---: | ---: | ---: |
| Giữ mức hiện tại | 0,799 | 0,844 | 0,803 | 0,845 |
| Cùng giờ tuần trước | 0,882 | 0,884 | 0,863 | 0,857 |
| Logistic Regression | 0,931 | 0,938 | 0,935 | 0,947 |
| **Random Forest** | **0,943** | **0,942** | **0,942** | **0,955** |

Ma trận nhầm lẫn và điểm chưa làm tròn được xuất từ cùng lần chạy. [Biểu đồ đánh giá](reports/figures/ma_tran_nham_lan.png) · [Kết quả đầy đủ](reports/results.json)

## Giới hạn

- Dữ liệu thuộc một điểm đo và một hướng di chuyển. Cần thêm tốc độ xe để đánh giá ùn tắc. Dữ liệu đánh giá kết thúc tháng 9/2018.
- Giờ thiếu thời tiết hoặc lưu lượng trễ được điền bằng thống kê train. Kết quả đánh giá chung loại các mốc thiếu dữ liệu đối chiếu tuần trước.
- Ngày thay đổi do lễ, thời tiết hoặc sự kiện chỉ có thể đối chiếu từ bản ghi. Cờ bất thường chỉ cho biết mức độ khác biệt với tham chiếu train.

## Thành viên

| Họ và tên | MSSV |...|
| Nguyễn Xuân Cương| 12424043 |...|
| | | |

## Tài liệu và kho tham khảo

- [Metro Interstate Traffic Volume · UCI](https://doi.org/10.24432/C5X60B)
- [K-means · scikit-learn](https://scikit-learn.org/stable/modules/clustering.html#k-means)
- [Phòng tránh rò rỉ dữ liệu · scikit-learn](https://scikit-learn.org/stable/common_pitfalls.html#data-leakage)
- [Kiểm thử FastAPI](https://fastapi.tiangolo.com/tutorial/testing/)
- [Kho mẫu FastAPI của Render](https://github.com/render-examples/fastapi)
