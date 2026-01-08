# 大码头 · 前端（art-landing 版）

参照 `https://ui.oiloil.org/art-landing/` 重做的前端：暖奶油底、松墨绿、衬线大标题，
核心是首屏那面 **-8° 倾斜、双向对流的课程封面墙**。8 门课的封面不是图床里的静态图，
而是「一张画面 + 一套排版」现场拼出来的迷你页面，所以在任何尺寸下都成立。

```bash
cd frontend-v2
npm run dev     # http://localhost:5174
npm run build   # 产出 dist/
```

`node_modules` 是指向 `../frontend/node_modules` 的目录联接（依赖版本一致）。
想要独立依赖：删掉联接后 `npm install`。原来的 `frontend/` 一行没动。

## 动态效果怎么做的

参考站的实现（从其 CSS 里还原）：一面超出画框的墙，倾斜 -8°，两条轨道反向平移，
再叠一个双向渐变遮罩把边缘吃掉。这里的做法一样：

| 元素 | 做法 |
| --- | --- |
| `.wall` | `overflow:hidden` + 两条 `mask-image` 取交集 → 左右各淡出 7%、上方淡出、底部淡出 |
| `.wall__tilt` | `inset:-16% -10%; transform:rotate(-8deg)`，让卡片越过画框 |
| `.wall__track` | `width:max-content` + `@keyframes wall-scroll`，一行 52s、反向一行 60s |
| 接缝 | 一行放两遍，位移 `calc(-50% - gap/2)`，正好是一组的宽度 |
| 暂停 | 悬停暂停、`IntersectionObserver` 滚出视口自动暂停、右上角按钮可手动暂停（`aria-pressed`） |
| 减弱动效 | 全局 `prefers-reduced-motion` 关掉位移 |

封面本身是 `CoverSheet.vue`：`container-type:inline-size`，字号全部用 `cqw`，
所以同一张封面在首屏 268px 的卡片里、课程格 360px 的缩略图里、详情页 700px 的大图里，
标题、小界面、行距会按比例一起长——像同一张页面被缩放了三次。

## 设计变量（取自参考站）

```css
--bg:#faf8f1   --stage:#f5f3ec   --ink:#1b2822   --ink-deep:#141d18
--soft:#526157 --muted:#606b60  --line:#dcded3  --hairline:#e3e7e2
--chip:#e8eddf --accent:#354c3a --hl:#ffe28a
--serif:"Instrument Serif","Songti SC","Noto Serif SC",SimSun,Georgia,serif
```

`Instrument Serif` 自托管在 `public/fonts/`（SIL OFL，来自参考项目的同名字体包）；
中文回落到宋体系。按钮是药丸形，主按钮墨绿、次按钮白底描边，头部小按钮用鼠尾草淡块
——都是参考站原样的处理。

## 页面

| 路由 | 内容 |
| --- | --- |
| `/` | 首屏封面墙 → 七位智能体 → 深色宣言区 → 八门课 → 收尾 |
| `/courses` | 课程广场：单行封面带 + 方向筛选 + 搜索 + 3 列课程格 |
| `/courses/:id` | 课程详情：大封面、元信息、章节大纲、协作智能体、相关课程 |
| `/login` | 登录（左画面右表单，任意账号可进） |
| 其它 | 404 |

## 目录

```
public/
  art/hero-plate.jpg        首屏底图（原创油画感画面）
  art/covers/*.jpg          8 张课程封面画面
  fonts/                    Instrument Serif
src/
  styles/base.css           设计变量、按钮、排版、动效降级
  data/courses.js           8 门课的结构化数据
  data/blurbs.js            详情页导语
  components/CoverSheet.vue 封面（迷你页面，容器查询驱动）
  components/CoverWall.vue  倾斜双向封面墙
  components/CourseCard.vue 课程格卡片
  components/SiteHeader.vue SiteFooter.vue
  views/                    Home / Courses / Course / Login / NotFound
```

## 关于封面画面

8 张画面是按课程气质逐张生成的原创图（浅滩浮叶、蓝晒植物、积云、双色丝网、
玄武岩、深海荧光、极地冰原、霜玻璃玫瑰），不是参考站的素材，也没有版权问题。
要换成真实课程图：改 `src/data/courses.js` 里的 `id`（对应 `public/art/covers/<id>.jpg`）
或直接换 `CoverSheet.vue` 里的 `:src`，版式不用动。

## 还没做

- 后端接口：这次只做前端与视觉，没有连 `api/`。原来的接口约定（`{code,message,data}`、
  `token` 头）如果需要，可以按页面逐个接。
- 学习页（播放/作答）：`开始学习` 现在滚动到大纲。
