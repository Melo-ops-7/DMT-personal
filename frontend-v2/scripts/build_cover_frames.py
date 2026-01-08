"""为每张课程封面生成一张「边缘延展」底图。

思路：把原图按原比例放进 16:9 画布中间（contain，不拉伸不变形），
四周的空隙用图片最外一圈像素向外拉长填充（边缘复制，不是缩放），
最后整体做一次小半径模糊，把拉长的条纹柔化掉。

这样卡片空隙里的颜色就是封面自己的边缘色，跟主图接得上，
而不是把整张图 cover 放大后混出来的脏颜色。
"""

import os
from PIL import Image, ImageFilter

SRC = 'public/art/wall'
OUT = 'public/art/wall/frame'
TW, TH = 320, 180          # 底图尺寸（16:9），模糊过，不需要高清
BLUR = 6
QUALITY = 86


def edge_extend(img: Image.Image, tw=TW, th=TH) -> Image.Image:
    iw, ih = img.size
    scale = min(tw / iw, th / ih)
    nw = max(1, round(iw * scale))
    nh = max(1, round(ih * scale))
    core = img.resize((nw, nh), Image.LANCZOS)

    canvas = Image.new('RGB', (tw, th), core.getpixel((0, 0)))
    x = (tw - nw) // 2
    y = (th - nh) // 2

    # 上 / 下两条：把第一行、最后一行像素沿高度拉长
    if y > 0:
        canvas.paste(core.crop((0, 0, nw, 1)).resize((nw, y), Image.BILINEAR), (x, 0))
        canvas.paste(core.crop((0, nh - 1, nw, nh)).resize((nw, th - nh - y), Image.BILINEAR),
                     (x, y + nh))

    # 左 / 右两条：把第一列、最后一列像素沿宽度拉长
    if x > 0:
        canvas.paste(core.crop((0, 0, 1, nh)).resize((x, nh), Image.BILINEAR), (0, y))
        canvas.paste(core.crop((nw - 1, 0, nw, nh)).resize((tw - nw - x, nh), Image.BILINEAR),
                     (x + nw, y))

    canvas.paste(core, (x, y))
    return canvas


def main():
    os.makedirs(OUT, exist_ok=True)
    files = sorted(f for f in os.listdir(SRC) if f.lower().endswith(('.jpg', '.jpeg', '.png', '.webp')))
    made = 0
    for f in files:
        src = os.path.join(SRC, f)
        if not os.path.isfile(src):
            continue
        out = os.path.join(OUT, os.path.splitext(f)[0] + '.jpg')
        with Image.open(src) as im:
            base = edge_extend(im.convert('RGB'))
        base = base.filter(ImageFilter.GaussianBlur(BLUR))
        base.save(out, 'JPEG', quality=QUALITY, optimize=True, progressive=True)
        made += 1
    total = sum(os.path.getsize(os.path.join(OUT, n)) for n in os.listdir(OUT))
    print(f'generated {made} frames, {total / 1024:.0f} KB total')


if __name__ == '__main__':
    main()
