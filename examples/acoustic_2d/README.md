# 2D 声学示例（COMSOL 热黏声学）

一个 2D 截面的热黏声学算例（COMSOL `ThermoacousticsSinglePhysics`，频域，入射平面波 1 Pa）。

![|p| 场](field_panel6_db.png)

- 几何：实件几何（齿厚 8.0 / 齿间 11.67 / 麦孔 Φ6.2×4 + 后腔 Φ14×6），取 2D 中面
- 频点：700 / 900 / 1200 Hz；缝高 1.84 mm（下排）与 50 mm 全开（上排）各一组
- 色标：|p| / 1 Pa（dB），统一色标

![麦位 |p| 随频率](curve_p_vs_f.png)

数据来自作者声学项目的历史 COMSOL 运行结果（研究数据，非论文结论）。

复现同类 2D 求解通路：`python cae_lanes/comsol.py --name demo --L 0.75 --H 0.15 --freqs 150,450,900`（本机实测：3 频点 / 5036 单元 / 27 s）。
