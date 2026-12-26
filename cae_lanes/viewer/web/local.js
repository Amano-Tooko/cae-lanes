// Served only by the explicit loopback entry point.
const paramLabels = {
  length: "长度|Length",
  width: "宽度|Width",
  height: "高度|Height",
  diameter: "孔径|Diameter",
  thickness: "厚度|Thickness",
  young: "弹性模量|Young modulus",
  poisson: "泊松比|Poisson ratio",
  traction: "拉应力|Traction",
  load: "载荷|Load",
};
const steps = [
  "建模|Model",
  "网格|Mesh",
  "求解|Solve",
  "读取|Read",
  "独立复核|Recheck",
  "收敛判断|Convergence",
  "报告生成|Report",
];
async function api(action, body) {
  return (
    await fetch("/" + action, {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-CAE": "viewer" },
      body: JSON.stringify(body),
    })
  ).json();
}
$("edit").hidden = false;
$("edit").onclick = () => {
  stop();
  draw();
  const keys = Object.keys(params).filter((k) => k in paramLabels);
  const maxLevel = plate ? 7 : 5;
  modal(
    "<h2>" +
      t("新建线性静力分析|New linear static study") +
      '</h2><form id="inputs"><fieldset id="inputsBody">' +
      keys
        .map(
          (k) =>
            "<label>" +
            t(paramLabels[k]) +
            " " +
            ({ young: "MPa", traction: "MPa", load: "N", poisson: "" }[k] ??
              "mm") +
            '<input type="number" step="any" required id="p' +
            k +
            '" value="' +
            params[k] +
            '"></label>',
        )
        .join("") +
      "<label>" +
      t("网格级数|Levels") +
      '<input id="count" type="number" min="3" max="' +
      maxLevel +
      '" value="' +
      maxLevel +
      '" required></label><label>Quest<input type="checkbox" id="quest" ' +
      (questAvailable ? "" : "disabled") +
      '></label></fieldset><canvas id="preview" height="105" width="480"></canvas><p id="estimate"></p><button class="primary" id="submit">' +
      t("运行 CalculiX|Run CalculiX") +
      '</button> <button id="cancel" type="button" hidden>' +
      t("取消任务|Cancel job") +
      '</button></form><pre id="progress"></pre>',
  );
  const values = () =>
    Object.fromEntries(keys.map((k) => [k, +$("p" + k).value]));
  function preview() {
    const p = values(),
      g = $("preview").getContext("2d"),
      h = plate ? p.width : p.height,
      l = p.length,
      s = Math.min(440 / l, 90 / h);
    g.clearRect(0, 0, 480, 105);
    g.fillStyle = "#359dba";
    g.beginPath();
    g.rect(240 - (l * s) / 2, 52 - (h * s) / 2, l * s, h * s);
    if (plate && p.diameter > 0 && s > 0 && isFinite(s)) {
      g.moveTo(240 + (p.diameter * s) / 2, 52);
      g.arc(240, 52, (p.diameter * s) / 2, 0, Math.PI * 2);
    }
    g.fill("evenodd");
    const n = +$("count").value;
    $("estimate").textContent =
      t("几何预览 · 尚未求解 · |Geometry preview · Unsolved · ") +
      (plate
        ? 6 * 2 ** (n - 1) + t(" 孔弧分段| arc divisions")
        : 10 * 8 ** (n - 1) + t(" 单元| cells")) +
      t(
        "。细网格将增加内存、磁盘和计算时间。| · Fine levels use more RAM, disk and time.",
      );
    $("progress").textContent = "";
  }
  preview();
  $("inputsBody").oninput = preview;
  $("inputs").onsubmit = async (e) => {
    e.preventDefault();
    const job = {
      kind: plate ? "plate" : "beam",
      levels: +$("count").value,
      params: values(),
      quest: $("quest").checked,
    };
    $("modal").oncancel = (e) => e.preventDefault();
    $("inputsBody").disabled =
      $("submit").disabled =
      $("close").disabled =
        true;
    $("estimate").textContent = t("正在求解…|Running…");
    try {
      let { id, error } = await api("run", job);
      if (error) throw Error(error);
      $("cancel").hidden = false;
      $("cancel").onclick = () => api("cancel", { id });
      for (;;) {
        const r = await api("status", { id });
        $("progress").textContent = Object.values(r.state || {})
          .map(
            (s, i) =>
              t(steps[i]) +
              "    " +
              (s === "running" && r.cancelled
                ? t("已取消|Cancelled")
                : s === "running" && r.error
                  ? t("失败|Failed")
                  : t(
                      {
                        running: "执行中|Running",
                        ok: "完成|Done",
                        waiting: "等待|Pending",
                        failed: "未通过|Failed",
                        blocked: "已阻断|Blocked",
                      }[s],
                    )),
          )
          .join("\n");
        if (r.receipts?.length)
          $("progress").textContent +=
            "\nQuest · " +
            r.receipts
              .map(
                (x) => x.step + " " + (x.verdict || x.nodeId || x.gateId || ""),
              )
              .join("  ");
        if (r.error) throw Error(r.error);
        if (r.cancelled) {
          $("estimate").textContent = t("任务已取消|Cancelled");
          break;
        }
        if (r.result) {
          const k = "job" + id + "_";
          cases[k] = r.result;
          switchCase(k);
          $("estimate").textContent =
            t("求解完成|Solved") +
            " · " +
            (r.result.passed
              ? t("验收通过|Passed")
              : t("仅供诊断，禁止交付|Diagnostic only, delivery blocked") +
                " · " +
                r.result.failed.join(", "));
          break;
        }
        await new Promise((r) => setTimeout(r, 400));
      }
    } catch (e) {
      $("estimate").textContent = t("求解失败|Failed") + " · " + e.message;
    } finally {
      $("modal").oncancel = null;
      $("inputsBody").disabled =
        $("submit").disabled =
        $("close").disabled =
          false;
      $("cancel").hidden = true;
    }
  };
};

if (responseAvailable) {
  $("responseGuide").hidden = true;
  const link = document.createElement("button");
  link.dataset.t = "响应分析 ↗|Responses ↗";
  link.textContent = t(link.dataset.t);
  link.onclick = () => location.assign("response?lang=" + (en ? "en" : "zh"));
  $("tour").after(link);
  $("hint").hidden = true;
}
