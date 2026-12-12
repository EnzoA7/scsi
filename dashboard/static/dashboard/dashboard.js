(() => {
  const dataNode = document.getElementById('dashboard-chart-data');
  if (!dataNode || !window.ApexCharts) return;

  const charts = JSON.parse(dataNode.textContent);
  const palette = ['#3454d1', '#13c56b', '#ffa21d', '#ff4d4d', '#6c5dd3', '#11a8c1'];
  const money = (value) => new Intl.NumberFormat('pt-BR', {
    style: 'currency',
    currency: 'BRL',
    maximumFractionDigits: 0,
  }).format(value);

  function render(selector, emptyKey, options, hasData) {
    const container = document.querySelector(selector);
    const empty = document.querySelector(`[data-chart-empty="${emptyKey}"]`);
    if (!container || !hasData) {
      if (empty) empty.hidden = false;
      return;
    }
    if (empty) empty.hidden = true;
    const chartConfig = {
      chart: {
        height: options.height || 280,
        width: '100%',
        type: options.type,
        toolbar: { show: false },
        fontFamily: 'Inter, sans-serif',
        animations: { enabled: false },
      },
      colors: options.colors || palette,
      series: options.series,
      dataLabels: options.dataLabels ?? { enabled: false },
      legend: { position: 'bottom', fontSize: '12px' },
      grid: { borderColor: '#e8ecf3', strokeDashArray: 4 },
      tooltip: { y: { formatter: options.formatter || ((value) => value) } },
      noData: { text: 'Sem dados no período' },
    };

    // Only pass defined chart options so undefined values do not erase ApexCharts defaults.
    ['labels', 'plotOptions', 'stroke', 'xaxis', 'yaxis'].forEach((key) => {
      if (options[key] !== undefined) {
        chartConfig[key] = options[key];
      }
    });

    new ApexCharts(container, chartConfig).render();
  }

  const monthly = charts.monthly;
  render('#monthly-chart', 'monthly', {
    type: 'area',
    height: 310,
    colors: [palette[0], palette[1]],
    series: [
      { name: 'Prêmios', data: monthly.premiums },
      { name: 'Comissões', data: monthly.commissions },
    ],
    xaxis: { categories: monthly.labels, labels: { rotate: -30 } },
    stroke: { curve: 'smooth', width: 2 },
    formatter: money,
  }, monthly.labels.length > 0);

  render('#branch-chart', 'branches', {
    type: 'donut',
    labels: charts.branches.labels,
    series: charts.branches.values,
    colors: charts.branches.colors.length ? charts.branches.colors : palette,
    formatter: (value) => `${value} apólice(s)`,
  }, charts.branches.values.length > 0);

  render('#claims-chart', 'claims', {
    type: 'bar',
    labels: charts.claims.labels,
    series: [{ name: 'Sinistros', data: charts.claims.values }],
    plotOptions: { bar: { horizontal: false, borderRadius: 4, columnWidth: '48%' } },
    xaxis: { categories: charts.claims.labels },
  }, charts.claims.values.length > 0);

  render('#insurers-chart', 'insurers', {
    type: 'bar',
    labels: charts.insurers.labels,
    series: [{ name: 'Prêmio', data: charts.insurers.values }],
    plotOptions: { bar: { horizontal: true, borderRadius: 4, barHeight: '52%' } },
    xaxis: { categories: charts.insurers.labels },
    formatter: money,
  }, charts.insurers.values.length > 0);

  render('#productivity-chart', 'productivity', {
    type: 'bar',
    labels: charts.productivity.labels,
    series: [{ name: 'Apólices ativas', data: charts.productivity.values }],
    plotOptions: { bar: { horizontal: true, borderRadius: 4, barHeight: '52%' } },
    xaxis: { categories: charts.productivity.labels },
  }, charts.productivity.values.length > 0);
})();
