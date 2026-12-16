# Học IELTS mở

Dữ liệu cho mục IELTS (phần mở cho mọi người) trong tab Học của trang EnViet.

- `content.json`: 30 bài tự soạn (Speaking, Listening, Reading, Writing), lộ trình 6 tuần và danh mục kho bài đọc
- `read/`: bài đọc đã tách câu theo đoạn (trang web tự dịch khi mở)
- `audio/`, `lines/`: bài nghe và thời gian từng câu, giọng tạo bằng Kokoro-82M, nghĩa dự phòng dịch bằng NLLB-200
- `noi-dung/`: bản soạn gốc, sửa ở đây rồi chạy lại `build.py`

## Nguồn và giấy phép

Các file `read/rd-*.json` lấy từ [OneStopEnglish Corpus](https://github.com/nishkalavallabhi/OneStopEnglishCorpus)
của Sowmya Vajjala và Ivana Lučić (2018), giấy phép
[CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). Đã thay đổi: chọn lọc bài, đặt lại tên bài,
sửa lỗi ký tự, tách câu. Bản đã thay đổi cũng theo giấy phép CC BY-SA 4.0.

> Vajjala, S. and Lučić, I. (2018). OneStopEnglish corpus: A new corpus for automatic readability assessment and
> text simplification. Proceedings of the 13th Workshop on Innovative Use of NLP for Building Educational Applications.

Các bài còn lại là bài tự soạn, không lấy từ đề thi hay sách luyện thi nào. IELTS là nhãn hiệu của các đơn vị sở hữu
IELTS; trang này không liên kết với họ.

## Ảnh TOEIC Part 1 (thư mục `photo/`)
Ảnh lấy từ bộ dữ liệu COCO 2017 (ảnh Flickr), chỉ chọn ảnh giấy phép CC BY 2.0 / CC BY-SA 2.0, đã kiểm lại giấy phép
trên Flickr. Tác giả, liên kết gốc và giấy phép từng ảnh nằm trong `photo/credits.json` và hiện dưới ảnh trong bài học.
Ảnh đã được chuyển sang JPEG; không chỉnh sửa nội dung. Phần mô tả và câu hỏi do người soạn tự viết.
