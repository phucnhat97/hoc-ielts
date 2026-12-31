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

Các bài Speaking s81–s165 dựa trên danh sách đề thi 9–12/2026 trong kho
[tya123233/ielts-speaking-questions-2026-sep-dec](https://github.com/tya123233/ielts-speaking-questions-2026-sep-dec)
(giấy phép [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), danh sách do Ashore duy trì). Chỉ lấy câu hỏi;
đáp án mẫu, từ vựng và lời giải do người soạn tự viết. Đã thay đổi: ghép câu hỏi thành bài, thêm đáp án.

Các chủ đề "Hội thoại: …" lấy từ [lin-says/everyday-english-conversations](https://github.com/lin-says/everyday-english-conversations)
(giấy phép [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)). Đã thay đổi: chọn lọc hội thoại mức dễ và vừa,
gộp mỗi 2 câu thành một đoạn, giữ lại cụm từ chính và nghĩa tiếng Việt, thu giọng đọc mới.

Các chủ đề "Từ vựng: …" lấy từ [designfuchen/word-atlas](https://github.com/designfuchen/word-atlas)
(dữ liệu theo [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), tác giả: Word Atlas contributors). Đã thay đổi:
chọn lọc từ, ghép 5 từ một bài, dùng câu ví dụ làm đoạn đọc, nghĩa tiếng Việt do máy dịch từ định nghĩa tiếng Anh, thu giọng đọc mới.

Các bài còn lại là bài tự soạn, không lấy từ đề thi hay sách luyện thi nào. IELTS là nhãn hiệu của các đơn vị sở hữu
IELTS; trang này không liên kết với họ.

## Ảnh TOEIC Part 1 (thư mục `photo/`)
Ảnh lấy từ bộ dữ liệu COCO 2017 (ảnh Flickr), chỉ chọn ảnh giấy phép CC BY 2.0 / CC BY-SA 2.0, đã kiểm lại giấy phép
trên Flickr. Tác giả, liên kết gốc và giấy phép từng ảnh nằm trong `photo/credits.json` và hiện dưới ảnh trong bài học.
Ảnh đã được chuyển sang JPEG; không chỉnh sửa nội dung. Phần mô tả và câu hỏi do người soạn tự viết.

## Cập nhật 24/12/2026
Thêm 12 chủ đề tự soạn (Tâm lý, Ngôn ngữ, Mua sắm, Thiên tai, 4 chủ đề Hội thoại đời sống, Giao tiếp công sở, Tài chính cá nhân, Du lịch và khách sạn, Sức khoẻ tinh thần). Chủ đề xếp theo nhóm bằng `TOPIC_ORDER` trong `build.py`; audio các chủ đề mới nằm ở kho `hoc-ielts-am-thanh`.

## Quy tắc số bài (25/12/2026)
Mỗi chủ đề của Kho bài đọc phải có ≥20 bài ở mỗi mức Dễ/Vừa/Khó, tối thiểu 200/250/300 từ. Kiểm bằng `nguon/dem2.py <tệp>`; thêm câu bằng `nguon/grow.py`; thu giọng và đẩy GitHub bằng `nguon/thu_chude.sh "<lời nhắn>"`.

## Bài nói cho hướng dẫn viên du lịch (31/12/2026)
1010 bài tự soạn, chia 113 chủ đề đứng đầu Kho bài đọc, có sẵn nghĩa tiếng Việt từng câu: Đà Lạt `rd-dl-001`–`100` (8 chủ đề), Đà Nẵng `rd-dn-001`–`084` (7), Hội An `rd-ha-001`–`046` (5; 041–046 là hội thoại hai giọng Guide/Guest), Hà Nội `rd-hn-001`–`100` (7; 091–100 là hội thoại), TP.HCM `rd-sg-001`–`100` (7; 091–100 là hội thoại), Huế `rd-hu-001`–`060` (6; 055–060 là hội thoại, hướng dẫn viên giọng nữ), Nha Trang `rd-nt-001`–`060` (7; 045–050 là hội thoại, 051–060 lịch sử), Phú Quốc `rd-pq-001`–`059` (7; 045–050 là hội thoại, 051–059 lịch sử), Hạ Long – Cát Bà `rd-hl-001`–`041` (6; 036–041 là hội thoại, hướng dẫn viên giọng nữ), Sa Pa – Hà Giang `rd-sh-001`–`060` (7; 055–060 là hội thoại), Ninh Bình `rd-nb-001`–`040` (6; 035–040 là hội thoại, hướng dẫn viên giọng nữ), miền Tây `rd-mt-001`–`060` (6; 053–060 là hội thoại), Quảng Bình `rd-qb-001`–`040` (6; 036–040 là hội thoại, hướng dẫn viên giọng nữ), Mũi Né `rd-mn-001`–`030` (6; 027–030 là hội thoại), Quy Nhơn – Phú Yên `rd-qn-001`–`030` (6; 027–030 là hội thoại; hướng dẫn viên nữ), Buôn Ma Thuột `rd-bm-001`–`030` (6; 027–030 là hội thoại), Côn Đảo `rd-cd-001`–`030` (6; 027–030 là hội thoại), Dùng chung mọi nơi `rd-dc-001`–`040` (4; toàn hội thoại; 020–040 hướng dẫn viên nữ).
Sửa lời ở `noi-dung/tour/<nơi>/`, rồi chạy `python tour.py` và `python tour.py --thu <kho hoc-ielts-am-thanh>`. Giọng đọc: Andrew (tiếng Anh),
Nam Minh (từ tiếng Việt), tạo bằng edge-tts. Nơi mới: thêm một dòng vào `PLACES` trong `tour.py` và mã `rd-<mã>-` vào `MOVED` trong `build.py`. Tên riêng máy đọc sai thì thêm cách đọc vào `SAY`. Các bài này viết đơn giản có chủ đích, chỉ có mức Dễ,
nên không theo quy tắc 20 bài mỗi mức.
