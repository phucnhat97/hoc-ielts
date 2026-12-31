"""Bài nói cho hướng dẫn viên du lịch: noi-dung/tour/<nơi>/*.txt -> read/rd-<mã>-NNN.json + các chủ đề đầu kho trong content.json.

python tour.py                        dựng bài đọc, cập nhật content.json (chạy lại bao nhiêu lần cũng được; build.py tự gọi)
python tour.py --thu <kho am-thanh>   thu giọng còn thiếu vào <kho>/audio/s/<mã câu>.mp3 (cần edge-tts và ffmpeg)

Mỗi tệp: '# Tên chủ đề'; mỗi bài '@ Title | Nghĩa | từ=/phiên âm/ nghĩa; …', rồi mỗi dòng một câu 'English | Tiếng Việt', dòng trống = sang đoạn.
Bài hội thoại: mỗi lượt là một đoạn, mở đầu bằng "Guide: " hoặc "Guest: ", thu hai giọng khác nhau.
"""
import asyncio
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PLACES = [("dl", "da-lat", "Hướng dẫn viên Đà Lạt"), ("dn", "da-nang", "Hướng dẫn viên Đà Nẵng"), ("ha", "hoi-an", "Hướng dẫn viên Hội An"), ("hn", "ha-noi", "Hướng dẫn viên Hà Nội"), ("sg", "sai-gon", "Hướng dẫn viên TP.HCM"), ("hu", "hue", "Hướng dẫn viên Huế"), ("nt", "nha-trang", "Hướng dẫn viên Nha Trang"), ("pq", "phu-quoc", "Hướng dẫn viên Phú Quốc"), ("hl", "ha-long", "Hướng dẫn viên Hạ Long – Cát Bà"), ("sh", "sa-pa", "Hướng dẫn viên Sa Pa – Hà Giang"), ("nb", "ninh-binh", "Hướng dẫn viên Ninh Bình"), ("mt", "mien-tay", "Hướng dẫn viên miền Tây"), ("qb", "quang-binh", "Hướng dẫn viên Quảng Bình"), ("mn", "mui-ne", "Hướng dẫn viên Mũi Né"), ("qn", "quy-nhon", "Hướng dẫn viên Quy Nhơn – Phú Yên"), ("bm", "buon-ma-thuot", "Hướng dẫn viên Buôn Ma Thuột"), ("cd", "con-dao", "Hướng dẫn viên Côn Đảo"), ("dc", "dung-chung", "Hướng dẫn viên Dùng chung")]
EN, VI = "en-US-AndrewNeural", "vi-VN-NamMinhNeural"
WHO = {"Guide": EN, "Guest": "en-US-AvaNeural"}  # bài hội thoại: "Guide: …" / "Guest: …" mở đầu mỗi lượt; nhãn không đọc
SWAP = ("rd-hu-", "rd-hl-", "rd-nb-", "rd-qb-", "rd-qn-", "rd-dc-02", "rd-dc-03", "rd-dc-040")  # nơi có hướng dẫn viên nữ, khách nam: đổi hai giọng cho nhau


def sid(text):
    """Mã băm cyrb53, khớp sentId() trong theme."""
    m = 0xFFFFFFFF
    a, b = 0xDEADBEEF, 0x41C6CE57
    raw = text.strip().encode("utf-16-le")
    for i in range(0, len(raw), 2):
        c = raw[i] | raw[i + 1] << 8
        a, b = (a ^ c) * 2654435761 & m, (b ^ c) * 1597334677 & m
    a = (a ^ a >> 16) * 2246822507 & m
    a ^= (b ^ b >> 13) * 3266489909 & m
    b = (b ^ b >> 16) * 2246822507 & m
    b ^= (a ^ a >> 13) * 3266489909 & m
    n, s = 4294967296 * (2097151 & b) + a, ""
    while n:
        n, r = divmod(n, 36)
        s = "0123456789abcdefghijklmnopqrstuvwxyz"[r] + s
    return s or "0"


def load():
    topics, reads = [], []
    for code, folder, src in PLACES:
        n = 0
        for f in sorted((HERE / "noi-dung" / "tour" / folder).glob("*.txt")):
            head, *lessons = f.read_text(encoding="utf-8").strip().split("\n@ ")
            topic = {"title": head[2:].strip(), "items": []}
            topics.append(topic)
            for piece in lessons:
                n += 1
                first, *lines = piece.split("\n")
                title, vi, keys = first.split(" | ")
                rows, para = [], 1
                for x in lines:
                    if x.strip():
                        en, nghia = x.split(" | ")
                        rows.append([para, en.strip(), nghia.strip()])
                    elif rows and rows[-1][0] == para:
                        para += 1
                rid = f"rd-{code}-{n:03d}"
                reads.append({"id": rid, "title": title, "vi": vi, "src": "Bài tự soạn · " + src,
                              "keys": [[p.strip() for p in k.split("=", 1)] for k in keys.split(";")], "ose": False,
                              "lv": {"e": rows}, "au": [], "au2": ["e"]})
                w = len(re.findall(r"\w+", " ".join(r[1] for r in rows)))
                # bài chỉ có một mức; ghi số từ ở cả ba cột để chọn mức đọc nào cũng thấy bài
                topic["items"].append([rid, title, vi, w, w, w, "eia"])
    return topics, reads


def main():
    topics, reads = load()
    for r in reads:
        (HERE / "read" / f"{r['id']}.json").write_text(json.dumps(r, ensure_ascii=False), encoding="utf-8")
    p = HERE / "content.json"
    d = json.loads(p.read_text(encoding="utf-8"))
    ours = tuple(f"rd-{c}-" for c, _, _ in PLACES)
    d["library"] = topics + [t for t in d["library"] if not t["items"][0][0].startswith(ours)]
    p.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    print("tour:", len(topics), "chủ đề,", len(reads), "bài", flush=True)


SAY = {r"K'Ho": "Kuh Haw", "WiFi": "Wi-Fi", r"(?<!Da )\bLat\b": "Laht", r"\bSre\b": "Sray",
       r"(?<!written )\bMy Son\b": "Mee Sun", r"\bMy Khe\b": "Mee Kheh", r"\bHue\b": "Hweh", r"\bHoi An\b": "Hoy Ahn", r"\bCham\b": "Chahm", r"\bTra Que\b": "Trah Kweh",
       r"\bCo Tu\b": "Kuh Too", r"\bXo Dang\b": "Soh Dahng", r"\bThu Bon\b": "Too Bone", r"\bNam O\b": "Nahm Oh", r"\bLy Son\b": "Lee Sun", r"\bCam Kim\b": "Kahm Keem", r"\bKim Bong\b": "Keem Bohng", r"\bCam Nam\b": "Kahm Nahm", r"\bCam Ha\b": "Kahm Hah",
       r"(?i)\bcao lau\b": "cow lao",
       r"\bAn Duong Vuong\b": "Ahn Zoong Voong", r"\bDuong Lam\b": "Zoo-ong Lahm", r"\bHang Duong\b": "Hahng Zoong", r"\bHang Bac\b": "Hahng Back", r"\bHang Gai\b": "Hahng Guy",
       r"\bHang Thiec\b": "Hahng Tee-ek", r"\bHang Ma\b": "Hahng Mah", r"\bHang Trong\b": "Hahng Chong", r"\bHoan Kiem\b": "Hwan Kiem", r"\bLy Thai To\b": "Lee Tie Toh",
       r"\bLy Thai Tong\b": "Lee Tie Tohng", r"\bThe Huc\b": "Tay Hook", r"\bNguyen\b": "Nwin", r"\bVan Sieu\b": "Vahn See-oo", r"\bNgoc Son\b": "Nyop Sun",
       r"\bTran Hung Dao\b": "Chun Hoong Dow", r"\bDong Xuan\b": "Dong Swan", r"\bLong Bien\b": "Long Bee-en", r"\bPhan Dinh Phung\b": "Fahn Ding Foong", r"\bQuan Chuong\b": "Kwahn Choo-ong",
       r"\bQuang Ba\b": "Kwahng Bah", r"\bBa Dinh\b": "Bah Ding", r"\bDinh Le\b": "Ding Lay", r"\bTran Quoc\b": "Chun Kwok", r"\bHoa Lo\b": "Hwah Law",
       r"\bQuan Thanh\b": "Kwahn Tang", r"\bTran Vu\b": "Chun Voo", r"\bHai Ba Trung\b": "Hi Bah Chung", r"\bTrung Trac\b": "Choong Chuck", r"\bCo Loa\b": "Koh Lwah",
       r"\bMy Chau\b": "Mee Chow", r"\bTruc Bach\b": "Chook Back", r"\bCha Ca\b": "Chah Kah", r"\bTa Hien\b": "Tah Hee-en", r"\bThanh Tri\b": "Tang Chee",
       r"\bTrang Tien\b": "Chahng Tee-en", r"\bTeu\b": "Tay-oo", r"\bMister Thu\b": "Mister Too", r"\bBat Trang\b": "Baht Chahng", r"\bVan Phuc\b": "Vahn Foop",
       r"\bQuang Phu Cau\b": "Kwahng Foo Koh", r"\bChuong village\b": "Choo-ong village", r"\bChuong Village\b": "Choo-ong Village", r"\bNgo Quyen\b": "Ngoh Kwin", r"\bSon Tinh\b": "Sun Ting",
       r"\bTrang An\b": "Chahng Ahn", r"\bHoa Lu\b": "Hwah Loo", r"\bMua Cave\b": "Moo-ah Cave", r"\bBa Vi\b": "Baa Vee", r"\bHmong and Dao\b": "Hmong and Zow",
       r"\bLe Loi\b": "Lay Loy", r"\bof Giong\b": "of Zohng", r"\bnamed Giang\b": "named Zahng", r"\bVong village\b": "Vawng village", r"\bEde\b": "Eh-deh",
       r"\bCat Linh\b": "Cat Ling", r"\bNoi Bai\b": "Noy By", r"\bBowl of Pho\b": "Bowl of Fuh", r"\bMa May\b": "Mah May",
       r"\bBen Thanh\b": "Ben Tang", r"\bBen Tre\b": "Ben Cheh", r"\bBui Vien\b": "Boo-ee Vee-en", r"\bCu Chi\b": "Koo Chee", r"\bCho Lon\b": "Chuh Lun",
       r"\bThien Hau\b": "Tee-en How", r"\bBach Dang\b": "Back Dahng", r"\bThu Thiem\b": "Too Tee-em", r"\bTan Dinh\b": "Tun Ding", r"\bThich Quang Duc\b": "Tick Kwahng Dook",
       r"\bQuach Dam\b": "Kwack Dahm", r"\bNha Rong\b": "Nyah Rohng", r"\bBinh Duong\b": "Bing Zoong", r"\bBinh Dong\b": "Bing Dohng", r"\bBinh Tay\b": "Bing Tay",
       r"\bBinh Chau\b": "Bing Chow", r"\bBa Ria\b": "Bah Ree-ah", r"\bVung Tau\b": "Voong Tao", r"\bCon Dao\b": "Cone Dow", r"\bSuoi Tien\b": "Soo-oy Tee-en",
       r"\bBa Son\b": "Bah Sun", r"\bHo Thi Ky\b": "Hoh Tee Kee", r"\bVo Thi Sau\b": "Vaw Tee Sow", r"\bCan Gio\b": "Kun Zaw", r"\bCan Tho\b": "Kun Tuh",
       r"\bCai Rang\b": "Kye Rahng", r"\bMy Tho\b": "Mee Taw", r"\bTay Ninh\b": "Tay Ning", r"\bCao Dai\b": "Cow Dye", r"\bTuong Binh Hiep\b": "Too-ong Bing Hee-ep",
       r"\bLai Thieu\b": "Lye Tee-oo", r"\bCat Tien\b": "Cat Tee-en", r"\bDong Nai\b": "Dohng Nye", r"\bLong Hai\b": "Long High", r"\bPhuoc Hai\b": "Foo-uk High",
       r"\bHo Tram\b": "Hoh Chahm", r"\bQuang Ngai\b": "Kwahng Nigh", r"\bNghe An\b": "Ngeh Ahn", r"\bmy friend Tai\b": "my friend Tie", r"\bmonth, Tai\b": "month, Tie", r"\bNgo Viet Thu\b": "Ngoh Vee-et Too", r"\bHuu Canh\b": "Hoo Kang", r"\bTran Van Lai\b": "Chun Vahn Lie", r"\bUncle Hoa\b": "Uncle Hwah",
       r"\bTruong Tien\b": "Choong Tee-en", r"\bNgu Binh\b": "Noo Bing", r"\bMister Tam\b": "Mister Tahm", r"\bGia Long\b": "Zah Long", r"\bMinh Mang\b": "Ming Mahng",
       r"\bBao Dai\b": "Bow Dye", r"\bKhai Dinh\b": "Kye Ding", r"\bKien Trung\b": "Kee-en Choong", r"\bDien Tho\b": "Zee-en Taw", r"\bTu Duc\b": "Too Dook",
       r"\bHoang\b": "Hwahng", r"\bThien Mu\b": "Tee-en Moo", r"\bThieu Tri\b": "Tee-oo Chee", r"\bHo Quyen\b": "Hoh Kwin", r"\bVoi Re\b": "Voy Reh",
       r"\bDuy Tan\b": "Zwee Tan", r"\bNam Phuong\b": "Nahm Foo-ong", r"\bAn Dinh\b": "Ahn Ding", r"\bTu Hieu\b": "Too Hee-oo", r"\bThich Nhat Hanh\b": "Tick Nyut Hahn",
       r"\bDong Ba\b": "Dong Bah", r"\bThuan An\b": "Twahn Ahn", r"\bThuy Bieu\b": "Twee Bee-oo", r"\bThuy Xuan\b": "Twee Swun", r"\bThanh Tien\b": "Tang Tee-en",
       r"\bcalled Sinh\b": "called Sing", r"\bHam Nghi\b": "Hahm Ngee", r"\bQuoc Hoc\b": "Kwok Hawp", r"\bGeneral Giap\b": "General Zahp", r"\bDong Khanh\b": "Dong Kang",
       r"\bTam Giang\b": "Tahm Zahng", r"\bThanh Toan\b": "Tang Twahn", r"\bThi Dao\b": "Tee Dow", r"\bBach Ma\b": "Back Mah", r"\bLap An\b": "Lup Ahn",
       r"\bLang Co\b": "Lahng Koh", r"\bHai Van\b": "High Vahn", r"\bBen Hai\b": "Ben High", r"\bHien Luong\b": "Hee-en Loo-ong", r"\bVinh Moc\b": "Ving Mohk",
       r"\bToday is Kate\b": "Today is Kah-teh",
       r"\bNha Trang\b": "Nyah Chahng",
       r"\bYa Trang\b": "Yah Chahng",
       r"\bKhanh Hoa\b": "Kahn Hwah",
       r"\bNinh Thuan\b": "Ning Too-un",
       r"\bNinh Hoa\b": "Ning Hwah",
       r"\bPhan Rang\b": "Fahn Rahng",
       r"\bHon Tre\b": "Hawn Cheh",
       r"\bHon Mun\b": "Hawn Moon",
       r"\bHon Chong\b": "Hawn Chohng",
       r"\bHon Vo\b": "Hawn Vuh",
       r"\bHon Lao\b": "Hawn Lau",
       r"\bDiep Son\b": "Dee-ep Suhn",
       r"\bDien Khanh\b": "Yee-en Kahn",
       r"\bLac Canh\b": "Lahk Kahn",
       r"\bCam Lam\b": "Kahm Lahm",
       r"\bCam Ranh\b": "Kahm Rahn",
       r"\bBau Truc\b": "Bough Chook",
       r"\bPo Klong Garai\b": "Poh Klong Gah-rye",
       r"\bPonagar\b": "Poh Nah-gar",
       r"\bPo Nagar\b": "Poh Nah-gar",
       r"\bThien Y A Na\b": "Tee-en Ee Ah Nah",
       r"\bLong Son\b": "Long Suhn",
       r"\bHuyen Tram\b": "Hwee-en Chahm",
       r"\bTay Son\b": "Tay Suhn",
       r"\bTram Huong\b": "Chahm Hoo-ong",
       r"\bTruong Sa\b": "Choo-ong Sah",
       r"\bCau Dat\b": "Kau Daht",
       r"\bKhoa\b": "Kwah",
       r"\bMister Nam\b": "Mister Nahm",
       r"\bTran Phu\b": "Chun Foo",
       r"\bPhu Quoc\b": "Foo Kwok",
       r"\bRach Gia\b": "Rahk Yah",
       r"\bHa Tien\b": "Hah Tee-en",
       r"\bAn Thoi\b": "Ahn Toy",
       r"\bMac Cuu\b": "Mahk Koo",
       r"\bHam Ninh\b": "Hahm Ning",
       r"\bDuong Dong\b": "Yoo-ong Dong",
       r"\bUncle Bay\b": "Uncle Bye",
       r"\bSuoi Tranh\b": "Soo-ey Chahn",
       r"\bSao Beach\b": "Saow Beach",
       r"\bRach Vem\b": "Rahk Vem",
       r"\bNguyen Trung Truc\b": "Nwin Choong Chook",
       r"\bNguyen Anh\b": "Nwin Ahn",
       r"\bHon Thom\b": "Hawn Tuhm",
       r"\bHo Quoc\b": "Hoh Kwok",
       r"\bGanh Dau\b": "Gahn Yow",
       r"\bDinh Cau\b": "Yin Kow",
       r"\bCua Can\b": "Koo-uh Kahn",
       r"\bAn Giang\b": "Ahn Yahng",
       r"\bKauthara\b": "Kow-tah-rah",
       r"\bVo Canh\b": "Vaw Kahn",
       r"\bHung Loc\b": "Hoong Lohk",
       r"\bVauban\b": "Voh-bahn",
       r"\bTrinh Phong\b": "Ching Fong",
       r"\bCan Vuong\b": "Kun Voo-ong",
       r"\bKhanh Son\b": "Kahn Suhn",
       r"\bRaglai\b": "Rahg-lye",
       r"\bHon Heo\b": "Hawn Heh-oh",
       r"\bC235\b": "C two three five",
       r"\bNwin Phan Vinh\b": "Nwin Fahn Ving",
       r"\bNinh Van\b": "Ning Vun",
       r"\bCau Da\b": "Kow Dah",
       r"\bOng Doi\b": "Ohng Doy",
       r"\bBa Lon Tuong\b": "Bah Lun Too-ong",
       r"\bSung Hung\b": "Soong Hoong",
       r"\bHon Dam\b": "Hawn Zum",
       r"\bTho Chu\b": "Toh Choo",
       r"\bCoi Nguon\b": "Koy Ngoo-un",
       r"\bBanh Uot\b": "Bahn Oo-ut",
       r"\bHa Long\b": "Hah Long",
       r"\bBai Tu Long\b": "Bye Too Long",
       r"\bLan Ha\b": "Lahn Hah",
       r"\bCat Ba\b": "Kaht Bah",
       r"\bQuang Ninh\b": "Kwahng Ning",
       r"\bHai Phong\b": "High Fawng",
       r"\bLinh\b": "Ling",
       r"\bSung Sot\b": "Soong Soht",
       r"\bTitov\b": "Tee-tov",
       r"\bThien Cung\b": "Tee-en Koong",
       r"\bDau Go\b": "Doh Goh",
       r"\bNgu Lam\b": "Ngoo Lum",
       r"\bViet Hai\b": "Vee-et High",
       r"\bVan Don\b": "Vun Dohn",
       r"\bLy Anh Tong\b": "Lee Ahn Tohng",
       r"\bTran Khanh Du\b": "Chun Kahn Zoo",
       r"\bTran Nhan Tong\b": "Chun Nyun Tohng",
       r"\bYen Tu\b": "Ee-en Too",
       r"\bTruc Lam\b": "Chook Lum",
       r"\bCam Pha\b": "Kahm Fah",
       r"\bHuy\b": "Hwee",
       r"\bSa Pa\b": "Sah Pah",
       r"\bSa Pas\b": "Sah Pahs",
       r"\bSapa\b": "Sah Pah",
       r"\bChapa\b": "Shah Pah",
       r"\bLao Cai\b": "Lao Kye",
       r"\bHoang Lien Son\b": "Hwahng Lee-en Suhn",
       r"\bHwahng Lien Son\b": "Hwahng Lee-en Suhn",
       r"\bHoang Lien\b": "Hwahng Lee-en",
       r"\bHwahng Lien\b": "Hwahng Lee-en",
       r"\bFansipan\b": "Fan-see-pahn",
       r"\bRed Dao\b": "Red Zow",
       r"\bthe Dao\b": "the Zow",
       r"\ba Dao\b": "a Zow",
       r"\b(?<!Bing )Tay(?! S| N)\b": "Tie",
       r"\bGiay\b": "Zay",
       r"\bNung\b": "Noong",
       r"\bLa Chi\b": "Lah Chee",
       r"\bMuong Hoa\b": "Moo-ong Hwah",
       r"\bLao Chai\b": "Lao Chye",
       r"\bTa Van\b": "Tah Vahn",
       r"\bCat Cat\b": "Kaht Kaht",
       r"\bO Quy Ho\b": "Oh Kwee Hoh",
       r"\bLai Chau\b": "Lye Chow",
       r"\bHam Rong\b": "Hahm Zohng",
       r"\bBac Ha\b": "Back Hah",
       r"\bHa Giang\b": "Hah Zahng",
       r"\bTuyen Quang\b": "Twee-en Kwahng",
       r"\bQuan Ba\b": "Kwahn Bah",
       r"\bTham Ma\b": "Tahm Mah",
       r"\bDong Van\b": "Dohng Vahn",
       r"\bMa Pi Leng\b": "Mah Pee Leng",
       r"\bMeo Vac\b": "Meh-oh Vahk",
       r"\bNho Que\b": "Nyaw Kweh",
       r"\bTu San\b": "Too Sahn",
       r"\bLung Cu\b": "Loong Koo",
       r"\bHwahng Su Phi\b": "Hwahng Soo Fee",
       r"\bHoang Su Phi\b": "Hwahng Soo Fee",
       r"\bHwahng A Tuong\b": "Hwahng Ah Too-ong",
       r"\bVuong Chinh Duc\b": "Voo-ong Ching Dook",
       r"\bVi Xuyen\b": "Vee Swee-en",
       r"\bKhau Vai\b": "Kow Vye",
       r"\bNinh Binh\b": "Ning Bing",
       r"\bTam Coc\b": "Tahm Kohk",
       r"\bBich Dong\b": "Bick Dohng",
       r"\bKim Son\b": "Kim Suhn",
       r"\bDinh Bo Linh\b": "Ding Boh Ling",
       r"\bKing Dinh\b": "King Ding",
       r"\bLe Hoan\b": "Lay Hwahn",
       r"\bKing Le\b": "King Lay",
       r"\bBai Dinh\b": "Bye Ding",
       r"\bVan Long\b": "Vahn Long",
       r"\bVan Lam\b": "Vahn Lahm",
       r"\bTran Luc\b": "Chun Look",
       r"\bTran family\b": "Chun family",
       r"\bPhat Diem\b": "Faht Zee-em",
       r"\bNwin Cong Tru\b": "Nwin Kohng Choo",
       r"\bNgo Dong\b": "Ngoh Dohng",
       r"\bMa Yen\b": "Mah Ee-en",
       r"\bDuong Van Nga\b": "Zoo-ong Vahn Ngah",
       r"\bThang Long\b": "Tahng Long",
       r"\bCuc Phuong\b": "Kook Foo-ong",
       r"\bThung Nham\b": "Toong Nyahm",
       r"\bNam Dinh\b": "Nahm Ding",
       r"\bHa Nam\b": "Hah Nahm",
       r"\bRach Gam\b": "Rack Gum",
       r"\bXoai Mut\b": "Soo-eye Moot",
       r"\bOc Eo\b": "Ock Eh-oh",
       r"\bBa The\b": "Bah Tay",
       r"\bVinh Te\b": "Ving Tay",
       r"\bThoai Ngoc Hau\b": "Twai Nawp How",
       r"\bChau Doc\b": "Chow Dohk",
       r"\bSam Mountain\b": "Sahm Mountain",
       r"\bCam Mountain\b": "Kum Mountain",
       r"\bTra Su\b": "Chah Soo",
       r"\bTram Chim\b": "Chahm Chim",
       r"\bSa Dec\b": "Sah Deck",
       r"\bCao Lanh\b": "Cow Lahn",
       r"\bDong Thap\b": "Dohng Tahp",
       r"\bKien Giang\b": "Kee-en Zahng",
       r"\bTien Giang\b": "Tee-en Zahng",
       r"\bHau Giang\b": "How Zahng",
       r"\bVinh Long\b": "Ving Long",
       r"\bMang Thit\b": "Mahng Tit",
       r"\bTra Vinh\b": "Chah Ving",
       r"\bBac Lieu\b": "Back Lyoo",
       r"\bSoc Trang\b": "Shock Chahng",
       r"\bCa Mau\b": "Kah Mow",
       r"\bMy Thuan\b": "Mee Too-un",
       r"\bBinh Thuy\b": "Bing Twee",
       r"\bHuynh Thuy Le\b": "Hwing Twee Lay",
       r"\bTran Trinh Huy\b": "Chun Ching Hwee",
       r"\bNwin Sinh Sac\b": "Nwin Sing Sack",
       r"\bNwin Thanh Nam\b": "Nwin Tahn Nahm",
       r"\bNwin Hue\b": "Nwin Hway",
       r"\bXeo Quyt\b": "Seh-oh Kweet",
       r"\bghe Ngo\b": "geh Ngoh",
       r"\banh Hai\b": "ahn High",
       r"\bDuong family\b": "Zoo-ong family",
       r"\bTam\b": "Tahm",
       r"\bQuang Binh Quan\b": "Kwahng Bing Kwahn",
       r"\bQuang Binh\b": "Kwahng Bing",
       r"\bQuang Tri\b": "Kwahng Chee",
       r"\bDong Hoi\b": "Dohng Hoy",
       r"\bDong Ha\b": "Dohng Hah",
       r"\bPhong Nha – Ke Bang\b": "Fong Nyah Keh Bahng",
       r"\bPhong Nha\b": "Fong Nyah",
       r"\bSon River\b": "Shawn River",
       r"\bHo Khanh\b": "Hoh Kahn",
       r"\bSon Doong\b": "Shawn Daw-ong",
       r"\bcalled Doong\b": "called Daw-ong",
       r"\bEn Cave\b": "Ehn Cave",
       r"\bmy cousin Dung\b": "my cousin Zoong",
       r"\bTan Hoa\b": "Tun Hwah",
       r"\bTu Lan\b": "Too Lahn",
       r"\bMooc Spring\b": "Mawk Spring",
       r"\bHa Tinh\b": "Hah Ting",
       r"\bQuang Phu\b": "Kwahng Foo",
       r"\bNhat Le\b": "Nyut Lay",
       r"\bDa Nhay\b": "Dah Nyigh",
       r"\bBong Lai\b": "Bohng Lye",
       r"\bGianh River\b": "Zahn River",
       r"\bTrinh in\b": "Ching in",
       r"\bDao Duy Tu\b": "Dow Zwee Too",
       r"\bTam Toa\b": "Tahm Twah",
       r"\bNwin Thi Suot\b": "Nwin Tee Swoot",
       r"\bSuot\b": "Swoot",
       r"\bVo Nwin Giap\b": "Vaw Nwin Zahp",
       r"\bDien Bien Phu\b": "Dee-en Bee-en Foo",
       r"\bRuc\b": "Rook",
       r"\bQuang Hoa\b": "Kwahng Hwah",
       r"\bLe Thuy\b": "Lay Twee",
       r"\bTuan\b": "Too-un",
       r"\bMai\b": "My",
       r"\bkhoai deo\b": "kwai zeh-oh",
       r"\bPhan Thiet\b": "Fahn Tyet",
       r"\bMui Ne\b": "Mooey Neh",
       r"\bLam Dong\b": "Lahm Dohng",
       r"\bVan Thuy Tu\b": "Vahn Twee Too",
       r"\bKe Ga\b": "Keh Gah",
       r"\bPo Sah Inu\b": "Poh Sah Ee-noo",
       r"\bKate festival\b": "Kah-tay festival",
       r"\bIt is Kate\b": "It is Kah-tay",
       r"\bDuc Thanh\b": "Zook Tahn",
       r"\bTeacher Thanh\b": "Teacher Tahn",
       r"\bCa Ty\b": "Kah Tee",
       r"\bSouphanouvong\b": "Soo-pah-noo-vong",
       r"\bHan Mac Tu\b": "Hahn Mahk Too",
       r"\bMong Cam\b": "Mohng Kum",
       r"\bLien Thanh\b": "Lee-en Tahn",
       r"\bMrs. Them\b": "Mrs. Taym",
       r"\bBac Binh\b": "Back Bing",
       r"\bBinh Duc\b": "Bing Dook",
       r"\bQuy Nhon\b": "Wee Nyun",
       r"\bPhu Yen\b": "Foo Yen",
       r"\bQuy Hoa\b": "Wee Hwah",
       r"\bTuy Hoa\b": "Twee Hwah",
       r"\bBinh Dinh\b": "Bing Ding",
       r"\bGia Lai\b": "Zah Lie",
       r"\bDak Lak\b": "Dahk Lahk",
       r"\bPleiku\b": "Play-koo",
       r"\bPhu Cat\b": "Foo Kaht",
       r"\bDieu Tri\b": "Zee-oh Chee",
       r"\bKy Co\b": "Kee Koh",
       r"\bEo Gio\b": "Eh-oh Zaw",
       r"\bGanh Da Dia\b": "Gahn Dah Dee-ah",
       r"\bGanh Ong\b": "Gahn Ohm",
       r"\bDien Cape\b": "Dee-yen Cape",
       r"\bMon Beach\b": "Mawn Beach",
       r"\bXep Beach\b": "Sep Beach",
       r"\bO Loan\b": "Oh Lwan",
       r"\bDo Ban\b": "Doh Bahn",
       r"\bCanh Tien\b": "Kahn Tee-en",
       r"\bVijaya\b": "Vee-jah-yah",
       r"\bQuang Trung\b": "Kwahng Choong",
       r"\bBui Thi Xuan\b": "Booey Tee Swun",
       r"\bTran Quang Dieu\b": "Chun Kwahng Zee-oh",
       r"\bNuoc Man\b": "Nook Mahn",
       r"\bMang Lang\b": "Mahng Lahng",
       r"\bGhenh Rang\b": "Geng Rahng",
       r"\bPhu My\b": "Foo Mee",
       r"\bBau Da\b": "Bow Dah",
       r"\bLong Phuoc\b": "Long Fook",
       r"\bDao Tan\b": "Dow Tun",
       r"\bSong Cau\b": "Song Koh",
       r"\bGo Thi Thung\b": "Gaw Tee Toong",
       r"\bVy\b": "Vee",
       r"\bY Ben\b": "Ee Ben",
       r"\bBuon Ma Thuot\b": "Boon Mah Twoot",
       r"\bThuot\b": "Twoot",
       r"\bBuon Don\b": "Boon Dawn",
       r"\bBan Don\b": "Bahn Dawn",
       r"\bBuon\b": "Boon",
       r"\bDray Nur\b": "Dry Noor",
       r"\bSerepok\b": "Seh-ray-pohk",
       r"\bLak Lake\b": "Lahk Lake",
       r"\bMnong\b": "Muh-nong",
       r"\bYok Don\b": "Yohk Dawn",
       r"\bKon Tum\b": "Kohn Toom",
       r"\bKhunjunob\b": "Koon-joo-nohp",
       r"\bname was Y Thu\b": "name was Ee Too",
       r"\bKhai comes\b": "Kye comes",
       r"\bLac Giao\b": "Lahk Zow",
       r"\bEa Sup\b": "Eh-ah Soop",
       r"\bYang Prong\b": "Yahng Prong",
       r"\bChe Man\b": "Cheh Mahn",
       r"\bKrong Pac\b": "Krong Pack",
       r"\bAko Dhong\b": "Ah-koh Dong",
       r"\bDam San\b": "Dahm Sahn",
       r"\bCon Son\b": "Kohn Sun",
       r"\bDam Trau\b": "Dahm Chow",
       r"\bTruc Van Cau\b": "Chook Vahn Kow",
       r"\bMai Thi Trau\b": "My Tee Chow",
       r"\bCau means\b": "Kow means",
       r"\bTrau means\b": "Chow means",
       r"\bBay Canh\b": "Bye Kahn",
       r"\bOng Dung\b": "Ohm Doong",
       r"\bTai Island\b": "Tie Island",
       r"\bAn Hai\b": "Ahn High",
       r"\bNui Mot\b": "Nooey Moht",
       r"\bPhu Hai\b": "Foo High",
       r"\bDat Do\b": "Dut Daw",
       r"\bMa Thien Lanh\b": "Mah Tee-en Lahn",
       r"\bPhi Yen\b": "Fee Yen",
       r"\bPrince Cai\b": "Prince Kye",
       r"\bPulo Condore\b": "Poolo Con-door",
       r"\bSaint-Saens\b": "San-Sohns"}  # chữ viết -> cách đọc
DIA = re.compile(r"[À-ÃÈ-ÊÌÍÒ-ÕÙÚÝà-ãè-êìíò-õùúýĂăĐđĨĩŨũƠơƯưẠ-ỹ]")
VN_PLAIN = {"xin", "ngon", "kem", "ma", "nem", "trang", "gia", "hai", "ba", "bao", "tay", "nha", "không", "con", "minh", "chay", "phin"}
# câu có từ tiếng Việt không dấu cần giọng Việt; từ có dấu thì tự nhận
FORCE = {"chi", "chay", "ngon", "ma", "phin", "kem", "ngon quá", "anh", "em", "xe", "mai"}


def lines(reads):
    """{câu hiển thị: (giọng, lời đọc)}; trong bài hội thoại, người nói giữ nguyên tới nhãn kế tiếp."""
    out = {}
    for r in reads:
        voice = EN
        who = dict(zip(WHO, reversed(WHO.values()))) if r["id"].startswith(SWAP) else WHO
        out.setdefault(r["title"], (EN, r["title"]))
        for _, t, _ in r["lv"]["e"]:
            m = re.match(r"(%s): " % "|".join(WHO), t)
            if m:
                voice = who[m[1]]
            new = (voice, t[m.end():] if m else t)
            if out.setdefault(t, new) != new:
                raise SystemExit(f"một câu hai giọng, hãy viết khác đi: {t}")
    return out


def parts(text, en=EN):
    """Chia câu thành [(giọng, đoạn)]: phần tiếng Việt (có dấu, hoặc trong ngoặc kép và thuộc FORCE) đọc bằng giọng Việt."""
    out = []
    for i, seg in enumerate(re.split(r'"', text)):
        if not re.search(r"\w", seg):
            continue
        if i % 2 and (DIA.search(seg) or seg.strip(" ,.!?").lower() in FORCE):
            out.append([VI, seg.strip(" ,")])
            continue
        words, run = seg.split(), []
        def is_vi(k):
            w = words[k].strip(",.!?:;()").lower()
            if DIA.search(w) and w not in ("lycée", "pâté"):
                return True
            near = [j for j in (k - 1, k + 1) if 0 <= j < len(words)]
            return w in VN_PLAIN and any(DIA.search(words[j]) for j in near)
        for k, w in enumerate(words):
            v = VI if is_vi(k) else en
            if run and run[-1][0] == v:
                run[-1][1] += " " + w
            else:
                run.append([v, w])
        out += run
    merged = []
    for v, x in out:
        if not re.search(r"\w", x):
            continue
        for a, b in SAY.items():
            x = re.sub(a, b, x)
        if merged and merged[-1][0] == v:
            merged[-1][1] += " " + x
        else:
            merged.append([v, x])
    return merged


def record(root):
    import edge_tts
    out = Path(root) / "audio" / "s"
    out.mkdir(parents=True, exist_ok=True)
    _, reads = load()
    texts = lines(reads)
    todo = [t for t in texts if not (out / f"{sid(t)}.mp3").exists()]
    print("câu", len(texts), "· cần thu", len(todo), flush=True)
    sem, bad, done = asyncio.Semaphore(8), [], [0]

    async def tts(voice, text):
        for k in range(7):
            try:
                async def grab():
                    return b"".join([m["data"] async for m in edge_tts.Communicate(text, voice).stream() if m["type"] == "audio"])
                b = await asyncio.wait_for(grab(), 45)
                if b:
                    return b
            except Exception as e:
                if k == 6:
                    print("lỗi", type(e).__name__, text[:60], flush=True)
            await asyncio.sleep(2 + 2 * k)
        raise RuntimeError(text)

    def join(bufs, target):
        """Nối các đoạn khác giọng: cắt khoảng lặng hai đầu từng đoạn rồi chèn nghỉ 0,09 giây."""
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            args, chain = [], ""
            for i, b in enumerate(bufs):
                f = Path(tmp) / f"{i}.mp3"
                f.write_bytes(b)
                args += ["-i", str(f)]
                cut = "silenceremove=start_periods=1:start_threshold=-45dB"
                pad = "0.09" if i < len(bufs) - 1 else "0.35"
                chain += f"[{i}:a]{cut},areverse,{cut},areverse,loudnorm=I=-20:TP=-2,aresample=24000,apad=pad_dur={pad}[a{i}];"
            chain += "".join(f"[a{i}]" for i in range(len(bufs))) + f"concat=n={len(bufs)}:v=0:a=1[o]"
            subprocess.run(["ffmpeg", "-v", "error", "-y", *args, "-filter_complex", chain, "-map", "[o]", "-ac", "1", "-ar", "24000",
                            "-b:a", "48k", "-map_metadata", "-1", str(target)], check=True)

    async def one(t):
        async with sem:
            try:
                ps = parts(texts[t][1], texts[t][0])
                bufs = [await tts(v, x) for v, x in ps]
                tmp = out / f"{sid(t)}.tmp.mp3"
                if len(bufs) == 1:
                    tmp.write_bytes(bufs[0])
                else:
                    await asyncio.to_thread(join, bufs, tmp)
                tmp.replace(out / f"{sid(t)}.mp3")
                done[0] += 1
                if done[0] % 300 == 0:
                    print("đã thu", done[0], flush=True)
            except Exception as e:
                bad.append((t, repr(e)[:120]))

    async def run():
        await asyncio.gather(*(one(t) for t in todo))
    asyncio.run(run())
    print("xong", done[0], "· lỗi", len(bad), *bad[:10], sep="\n", flush=True)


if __name__ == "__main__":
    if "--thu" in sys.argv:
        record(sys.argv[sys.argv.index("--thu") + 1])
    else:
        main()
