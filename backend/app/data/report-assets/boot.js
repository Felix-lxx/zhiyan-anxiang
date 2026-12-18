(() => {
  const teal = '#13796b';
  const amber = '#ad521e';
  const muted = '#526d68';
  const format = value => Number(value.toFixed(2));
  for (const figure of document.querySelectorAll('[data-patrol-chart]')) {
    const spec = JSON.parse(figure.dataset.patrolChart);
    const distance = figure.classList.contains('distance-chart');
    const key = distance ? 'distance' : 'coverage';
    const unit = distance ? '米' : '%';
    const chart = ReportECharts.init(figure.querySelector('.chart'), null, { renderer: 'svg' });
    const main = {
      type: 'line', name: distance ? '实测距离' : '累计覆盖',
      data: spec.points.map(point => [point.seconds, point[key], point.sequence]),
      showSymbol: !distance, symbol: 'circle', symbolSize: 6, connectNulls: false,
      itemStyle: { color: teal }, lineStyle: { width: 2, color: teal },
    };
    if (!distance) main.areaStyle = { color: '#deefe8' };
    const marks = spec.outcomes.map(outcome => ({
      name: outcome.label, xAxis: outcome.seconds,
      label: { position: 'insideEndTop', formatter: '{b}' },
    }));
    if (distance && spec.radius !== null) marks.push({
      name: '量程', yAxis: spec.radius,
      lineStyle: { color: muted }, label: { show: false },
    });
    if (marks.length) main.markLine = {
      silent: true, symbol: 'none', lineStyle: { type: 'dashed', color: amber },
      label: { color: amber, fontSize: 11 }, data: marks,
    };
    const series = [main];
    if (distance) series.push({
      type: 'scatter', symbolSize: 8, z: 3,
      data: spec.points.filter(point => point.distance !== null).map(point => ({
        value: [point.seconds, point.distance, point.sequence],
        itemStyle: { color: point.hit ? teal : amber },
      })),
    });
    const bySequence = new Map(spec.points.map(point => [point.sequence, point]));
    chart.setOption({
      animation: false, textStyle: { fontFamily: 'system-ui, "Microsoft YaHei", sans-serif' },
      grid: { left: 50, right: 27, top: 22, bottom: 40 },
      xAxis: { type: 'value', min: 0, max: spec.timeLimit, minInterval: 1,
        name: '演练秒', nameLocation: 'middle', nameGap: 25, nameTextStyle: { color: muted },
        axisLabel: { color: muted }, splitLine: { show: false } },
      yAxis: { type: 'value', min: 0, max: spec[distance ? 'distanceLimit' : 'coverageLimit'],
        axisLabel: { color: muted, formatter: value => format(value) + (distance ? '' : '%') },
        splitLine: { lineStyle: { color: '#dce8e3' } } },
      tooltip: { trigger: 'axis', renderMode: 'richText', confine: true, formatter: items => {
        const point = bySequence.get(items[0]?.value?.[2]);
        if (!point || point[key] === null) return '';
        const value = distance ? point.distance.toFixed(2) : point.coverage.toFixed(1);
        const detail = distance
          ? [point.result, point.streak === null ? null : `连续有效 ${point.streak} / ${spec.requiredHits} 次`]
          : [`已覆盖 ${point.covered} / ${point.eligible} 平方米`];
        return [`第 ${point.seconds} 秒 · 事件 #${point.sequence}`,
          `${main.name} ${value} ${unit}`, ...detail].filter(Boolean).join('\n');
      } },
      series,
    });
    new ResizeObserver(() => chart.resize()).observe(chart.getDom());
    window.addEventListener('beforeprint', () => chart.resize());
    window.addEventListener('afterprint', () => chart.resize());
  }
})();
