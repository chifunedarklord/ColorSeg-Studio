# Bộ kiểm tra ảnh thật — Oxford VGG iSeg

Nguồn: https://www.robots.ox.ac.uk/~vgg/data/iseg/ (Gulshan et al., CVPR 2010).

Tám ảnh được chọn cố định: banana1, bush, flower, llama, person1, teddy, scissors, cat_2007_000528. Đây là tập kiểm tra phát triển nhỏ, không đại diện toàn bộ bộ dữ liệu hoặc mọi tình huống triển khai. Ảnh và mask gốc được lấy từ archives `images.tgz` và `images-gt.tgz` trên trang của tác giả. Quyền đối với dữ liệu thuộc chủ sở hữu gốc; cần kiểm tra điều kiện sử dụng nguồn khi phân phối lại.

Mask: 0 = nền, 255 = tiền cảnh, 128 = vùng biên không chắc chắn. Khi bấm Bộ kiểm tra 8 ảnh, ứng dụng tự chọn thư mục mask và bật bỏ qua biên 128 trong batch. Không tự nạp ảnh lên canvas lúc khởi động.

`manifest.json` lưu tên và SHA-256 của các tệp. Benchmark phát triển trong `docs/benchmark-real-images.*` dùng thêm các nét vẽ foreground/background do tác giả cung cấp (`images-labels.tgz`), không dùng ground truth để khởi tạo thuật toán. Chạy batch từ giao diện dùng vùng khởi tạo do người dùng chọn, vì vậy kết quả có thể khác benchmark bằng nét vẽ này.
