# 本机响应分析 · 0.7.0

[English](responses.en.md) · [浏览九个工况](https://amano-tooko.github.io/cae-lanes/?guide=responses&lang=zh) · [公开静力查看器](README.md)

在浏览器里直接查看预计算的 [CalculiX 悬臂梁和开孔板](https://amano-tooko.github.io/cae-lanes/?case=plate&lang=zh)，或安装基础包运行 `cae-lanes-viewer`。这两种入口均无需商业软件。九工况导航展示使用方法。要看实际响应，需要在本机提供对应标准算例的结果目录。

## 第一步 · 安装

建议使用 Python 3.12 的独立环境、支持 WebGL 2 的浏览器。响应扩展会安装 NumPy、Matplotlib 和 Pillow。求解器按需单独安装并取得授权。

```sh
python -m pip install "cae-lanes[responses]==0.7.0"
cae-lanes-response --help
```

## 第二步 · 选择已有结果

例如已生成三维声学黑洞结果，可运行 `cae-lanes-response --sbh ../sbh-run --port 8786`，打开[本机剖切视图](http://127.0.0.1:8786/response?case=sbh&lang=zh)。已有全部七组目录时运行下面一行。删除没有准备的选项。前四项共用 Nastran 的两个目录，需成对提供。

```sh
cae-lanes-response --column ../column-run --dynamics ../dyn-run --explicit ../explicit-run --impact ../impact-run --duct ../duct-run --muffler ../muffler-run --sbh ../sbh-run --port 8786
```

| 本机工况 | URL 的 case 值 | 结果目录参数 | 操作与复核 |
|---|---|---|---|
| MSC Nastran SOL 105 | buckling | --column 与 --dynamics | 切换网格与屈曲振型，对照 Euler 临界力。线性屈曲不预测真实崩塌 |
| SOL 103 | modal | 同上 | 查看频率与归一化振型。显示振幅仅供示意 |
| SOL 108/111 | sweep | 同上 | 选频看幅相，对照直接法和模态法 |
| SOL 109/112 | pulse | 同上 | 拖动冲击时程，比较峰值和衰减率 |
| Abaqus/Explicit 杆振动 | bar | --explicit | 切换位移和能量，核对轴向运动 |
| Abaqus/Explicit 双杆接触 | impact | --impact | 定位接触与分离，核对冲量和动量 |
| COMSOL 直管 | duct | --duct | 查询复声压，对照平面波。三角面由导出点重建 |
| COMSOL 二维支管 | muffler | --muffler | 联动透射损失和声场，显示厚度为示意 |
| COMSOL 三维声学黑洞 | sbh | --sbh | 剖切四面体网格，查看幅相、无环对照和壁面功率 |

打开终端输出的回环地址，从“响应分析”进入。也可在地址后加 `/response?case=impact` 等。拖动曲线时显示最近的实际采样点。空格播放或暂停。频域动画展示相位循环。读数和时间轴给出物理量，显示倍率、重建三角面与图形插值均不参与验收。三维声学模型使用等效壁阻抗，报告离散峰，**峰位与峰高尚未严格收敛**。

服务在监听前复核输入与结果。检查失败时回到原始目录查看日志与缺失文件。不支持直接打开任意 ODB、F06 或 MPH。该命令不启动商业求解器。只在可信本机运行，勿转发端口。关闭前按 Ctrl+C。原始目录、图表及导出结果留在本机。

## 可选 · 在本机生成结果

**下列命令会实际启动商业软件。** 只运行已有相应授权的行。指定工作树外的新目录，避免覆盖旧结果。建议短英文可写路径。前两行使用 MSC Nastran，可通过 `CAE_NASTRAN_EXE` 配置。接下来两行需要 PATH 中的 Abaqus 和自带的 odbAccess。末三行需要 COMSOL 压力声学、配套 JDK 和 `CAE_COMSOL_ROOT`。三维扫频包含多级网格和无环对照。

```sh
python -m cae_lanes.nastran_buckling.column ../column-run --solve
python -m cae_lanes.nastran_dynamics.study ../dyn-run ../dyn-plots --solve
python -m cae_lanes.local_response.templates explicit ../explicit-run
python -m cae_lanes.local_response.impact ../impact-run
python -m cae_lanes.local_response.templates duct ../duct-run
python -m cae_lanes.local_response.silencer ../muffler-run
python -m cae_lanes.local_response.sbh ../sbh-run --solve
```

以上为已安装 wheel 的模块名。使用 Git 源码时，从仓库根目录将上面命令中的 `cae_lanes.` 换成 `examples.`。用 `python -m examples.local_response.serve` 加相同参数打开。参见[力学基准](../../examples/nastran_dynamics/README.md)、[碰撞与二维支管](../../examples/local_response/IMPACT_AND_MUFFLER.md)和[三维模型](../../examples/local_response/SBH.md)。
