// Re-fit the price axis to the visible bars after any horizontal zoom/pan.
// Plotly alone keeps the full-day y-range when you zoom into the last
// 15 minutes, which flattens the very moves you wanted to see.
(function () {
  const noUpdate = () => window.dash_clientside.no_update;
  const toMs = (v) => Date.parse(String(v).replace(" ", "T"));

  function fitY(gd, a, b) {
    let lo = Infinity, hi = -Infinity, vmax = 0;
    // _fullData holds decoded arrays (plotly.py sends numbers base64-packed).
    (gd._fullData || gd.data || []).forEach((tr) => {
      if (tr.visible === false || !tr.x) return;
      if (tr.yaxis === "y2" && tr.y) {  // volume pane: fit to the tallest visible bar
        for (let i = 0; i < tr.x.length; i++) {
          const t = toMs(tr.x[i]);
          if (t >= a && t <= b && +tr.y[i] > vmax) vmax = +tr.y[i];
        }
        return;
      }
      if ((tr.yaxis || "y") !== "y") return;
      const highs = tr.high || tr.y, lows = tr.low || tr.y;
      if (!highs) return;
      for (let i = 0; i < tr.x.length; i++) {
        const t = toMs(tr.x[i]);
        if (t < a || t > b) continue;
        const h = +highs[i], l = +lows[i];
        if (isFinite(h) && h > hi) hi = h;
        if (isFinite(l) && l < lo) lo = l;
      }
    });
    if (!isFinite(lo) || !isFinite(hi)) return;
    const pad = (hi - lo) * 0.08 || Math.abs(hi) * 0.01 || 1;
    const upd = { "yaxis.range": [lo - pad, hi + pad] };
    if (vmax > 0) upd["yaxis2.range"] = [0, vmax * 1.15];
    window.Plotly.relayout(gd, upd);
  }

  window.dash_clientside = Object.assign({}, window.dash_clientside, {
    desk: {
      autoscale: function (relayout, graphId) {
        if (!relayout) return noUpdate();
        const gd = document.querySelector("#" + graphId + " .js-plotly-plot");
        if (!gd || !window.Plotly) return noUpdate();
        if (relayout["xaxis.autorange"]) {
          window.Plotly.relayout(gd, { "yaxis.autorange": true });
          return noUpdate();
        }
        let x0 = relayout["xaxis.range[0]"], x1 = relayout["xaxis.range[1]"];
        if (relayout["xaxis.range"]) [x0, x1] = relayout["xaxis.range"];
        if (x0 === undefined || x1 === undefined) return noUpdate();
        fitY(gd, toMs(x0), toMs(x1));
        return noUpdate();
      },
    },
  });
})();
