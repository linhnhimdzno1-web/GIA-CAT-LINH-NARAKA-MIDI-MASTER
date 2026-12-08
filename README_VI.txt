NARAKA MIDI MASTER - HUONG DAN
==============================

1. YEU CAU
- Windows 10/11 64-bit.
- Python 3.10+ neu chay tu ma nguon.
- Ket noi Internet lan dau de cai thu vien mido.
- Phat am thanh tren Windows su dung MIDI output mac dinh cua he thong
  (thuong la Microsoft GS Wavetable Synth); khong can SoundFont/FluidSynth.
- Co the chon SoundFont .sf2/.sf3 va FluidSynth lam bo phat thay the.

2. CHAY UNG DUNG
- Cach de: nhap dup START.bat.
- Tao EXE: nhap dup BUILD_EXE.bat tren may Windows co Python 3.
- EXE sau khi build nam trong thu muc dist.

3. CHUC NANG
- Mo MIDI type 0/1; xem danh sach track va Piano Roll D3-D6.
- Fit toan bai, zoom, cuon ngang/doc.
- Keo not de doi cao do/thoi diem; keo mep phai de doi do dai.
- Them/xoa not, sua pitch/velocity/duration, Undo/Redo.
- Toi uu D3-D6 theo vai tro track uoc luong (be tram / giai dieu / dem), giu pitch class va cau nhac; khong xoa not.
- Phan tich tham khao tong, vai tro track va hop am uoc luong.
- Phat ban MIDI goc va ban da chinh sua de so sanh, qua bo phat GM mac dinh tren Windows.
- Xuat toan bai hoac rieng track; tu kiem tra du lieu sau khi xuat.

4. PHAT AM THANH
- Tren Windows, bam 'Phat ban chinh sua'. Ung dung gui cac su kien MIDI
  (program change, controller, note on/off...) den MIDI Mapper mac dinh.
- Neu may khong co MIDI output mac dinh, co the cai FluidSynth, chon SF2/SF3,
  roi bam phat lai.
- Am sac phu thuoc vao bo tieng MIDI/SoundFont tren may.

5. GIOI HAN CAN BIET
- Phan tich hoa am hien la uoc luong thong ke va goi y, khong tu dong viet lai
  hoa am hoac phoi khi. Khong tu y xoa not.
- Toi uu D3-D6 la dich octave giu pitch class, khong phai tu dong sang tac lai.
- EXE can duoc build va kiem thu tren Windows; moi truong phat trien Linux
  khong the xac nhan EXE Windows.

6. KIEM THU
Chay: py -3 -m unittest -v


7. CAC CAP NHAT GIAO DIEN VA CHINH SUA
- Overview/minimap hien thi toan bo bai; bam vao overview de nhay den doan can xem.
- Chon toc do phat 0.5x, 0.75x, 1.0x, 1.25x, 1.5x hoac 2.0x.
- Bat/tat track de loai track khoi preview va ban xuat hien tai; track tat duoc danh dau mau xam.
- Nhan dup vao vung trong Piano Roll de them not; pitch duoc gioi han trong MIDI 50-86.
- Phat doi chieu ban goc, ban toi uu va ban chinh sua thu cong.
- Xuat rieng ban goc, ban toi uu va ban hien tai; ban goc khong bi ghi de.
- Bao cao hien thi dai cao do truoc/sau, so not dich octave, thay doi pitch khac,
  so not them/xoa va thong ke tung track.

8. BUILD TREN GITHUB
- Moi commit tren main tu dong chay kiem thu, kiem tra cu phap va dong goi EXE Windows x64.
- Vao tab Actions, mo workflow Build Windows EXE va tai artifact NARAKA_MIDI_MASTER-Windows-x64.
- Artifact la EXE mot file; can chay thu tren may Windows de xac nhan thiet bi MIDI va am thanh thuc te.


9. NHAN DIEN VA GIAO DIEN WORKSTATION
- Giao diện desktop được tổ chức lại theo workflow: thanh lệnh chính, transport,
  danh sách track, Piano Roll, Note Inspector, bảng Note Events và báo cáo.
- Biểu tượng ứng dụng riêng: phím đàn kết hợp sóng âm, nền navy/xanh ngọc.
- Có thể tạo lại icon bằng: py -3 brand_assets.py
- Build_EXE.bat tự tạo icon và đóng gói vào EXE.
- Phím tắt: Ctrl+O mở MIDI, Ctrl+Z Undo, Ctrl+Y Redo, Delete xóa nốt,
  Ctrl+/- zoom.
- Kéo nốt ngoài vùng D3-D6: nốt được vẽ đỏ ở biên Piano Roll và có thể chọn.


10. SMART OPTIMIZER (STUDIO EDITION)
- Uoc luong vai tro track tu register va mat do hop am tai cac moc onset.
- Dung muc tieu register rieng cho be tram, giai dieu va dem/hoa am.
- Van uu tien thay doi octave it nhat; giu nguyen cac cum hop am va cau nhac
  neu co the. Dynamic Programming xu ly truong hop can ket hop nhieu dich chuyen.
- Track role la heuristic co the nham voi MIDI khong co ten nhac cu/track ro rang;
  xem thong bao va nghe doi chieu truoc khi xuat.
- Cac bai da nam trong D3-D6 duoc giu nguyen, khong bi day register chi vi muc tieu.
- Ten san pham: Gia Cat Linh x Naraka MIDI Master.


11. AN TOAN XUAT VA DOI CHIEU BAN NHAC
- Xuat MIDI qua tep tam trong cung thu muc; chi thay the tep dich sau khi
  doc lai va xac minh du cac su kien note-on/note-off. Neu xac minh that bai,
  tep dich cu duoc giu nguyen va tep tam duoc don dep.
- Track dang tat se bi loai khoi ban phat va ban xuat; track van duoc giu lai
  trong cau truc MIDI de khong lam mat metadata/thu tu track.
- Co nut phat rieng ban goc, ban toi uu gan nhat va ban dang chinh sua.
- Nut -12 / +12 dich octave rieng track dang chon; Undo/Redo van ho tro thao tac.
- Khong tu dong ghi de tep MIDI goc.
