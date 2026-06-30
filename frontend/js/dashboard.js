/**
 * 仪表盘页面逻辑模块
 * 负责 KPI 卡片、图表初始化与更新
 */
window.Dashboard = (function () {
    'use strict';

    // Chart.js 图表实例缓存
    var charts = {
        deviceStatus: null,
        deviceModel: null,
        deviceTrends: null,
        userStats: null
    };

    var currentPeriod = 'month';

    /**
     * 初始化仪表盘
     */
    function init() {
        loadAllData();
        bindEvents();
    }

    /**
     * 绑定事件
     */
    function bindEvents() {
        // 周期切换
        var periodSelect = document.getElementById('period-select');
        if (periodSelect) {
            periodSelect.addEventListener('change', function () {
                var newPeriod = periodSelect.value;
                if (newPeriod !== currentPeriod) {
                    currentPeriod = newPeriod;
                    loadTrendsData();
                }
            });
        }
    }

    /**
     * 加载所有仪表盘数据
     */
    function loadAllData() {
        loadOverviewData();
        loadDeviceStatusData();
        loadDeviceModelData();
        loadTrendsData();
        loadUserStatsData();
    }

    /**
     * 加载概览数据
     */
    function loadOverviewData() {
        var skeleton = document.getElementById('kpi-skeleton');
        if (skeleton) skeleton.style.display = '';

        window.Api.getOverview().then(function (data) {
            if (skeleton) skeleton.style.display = 'none';

            // 更新 KPI 卡片
            updateKpiCard('kpi-total-users', data.total_users, data.new_users_this_week, '较上周');
            updateKpiCard('kpi-total-devices', data.total_devices, data.new_devices_today, '较昨日');
            updateKpiCard('kpi-online-devices', data.online_devices, null, null, data.total_devices);
            updateKpiCard('kpi-active-users', data.active_users_today, null, null);
        }).catch(function () {
            if (skeleton) skeleton.style.display = 'none';
        });
    }

    /**
     * 更新单个 KPI 卡片
     */
    function updateKpiCard(elementId, value, change, changeLabel, total) {
        var card = document.getElementById(elementId);
        if (!card) return;

        var valueEl = card.querySelector('.kpi-value');
        var changeEl = card.querySelector('.kpi-change');

        if (valueEl) {
            valueEl.textContent = value !== undefined && value !== null ? value : '-';
        }

        if (changeEl && change !== undefined && change !== null) {
            var prefix = change >= 0 ? '+' : '';
            var isPercent = total !== undefined && total !== null;
            var changeText = isPercent
                ? Math.round((value / total) * 100) + '%'
                : prefix + change;
            changeEl.textContent = (changeLabel || '') + ' ' + changeText;
            changeEl.style.color = change >= 0 ? '#22C55E' : '#EF4444';
        } else if (changeEl) {
            changeEl.textContent = '';
        }
    }

    /**
     * 加载设备状态分布数据（环形图）
     */
    function loadDeviceStatusData() {
        var canvas = document.getElementById('chart-device-status');
        if (!canvas) return;

        window.Api.getDeviceStatus().then(function (data) {
            var labels = [];
            var values = [];
            var colors = [];
            var totalDevices = 0;

            if (data && data.length > 0) {
                for (var i = 0; i < data.length; i++) {
                    var item = data[i];
                    labels.push(item.label || item.name || '未知');
                    values.push(item.count || item.value || 0);
                    totalDevices += item.count || item.value || 0;
                    var colorMap = {
                        '在线': '#22C55E',
                        '离线': '#EF4444',
                        '未知': '#F59E0B'
                    };
                    colors.push(colorMap[item.label || item.name] || '#CBD5E1');
                }
            }

            if (charts.deviceStatus) {
                charts.deviceStatus.data.labels = labels;
                charts.deviceStatus.data.datasets[0].data = values;
                charts.deviceStatus.data.datasets[0].backgroundColor = colors;
                charts.deviceStatus.update();
            } else {
                charts.deviceStatus = new Chart(canvas.getContext('2d'), {
                    type: 'doughnut',
                    data: {
                        labels: labels,
                        datasets: [{
                            data: values,
                            backgroundColor: colors,
                            borderWidth: 0
                        }]
                    },
                    options: {
                        responsive: true,
                        maintainAspectRatio: true,
                        cutout: '70%',
                        plugins: {
                            legend: {
                                position: 'bottom',
                                labels: {
                                    padding: 16,
                                    usePointStyle: true,
                                    font: { size: 12 }
                                }
                            },
                            tooltip: {
                                callbacks: {
                                    label: function (context) {
                                        var total = context.dataset.data.reduce(function (a, b) { return a + b; }, 0);
                                        var pct = total > 0 ? Math.round((context.raw / total) * 100) : 0;
                                        return context.label + ': ' + context.raw + ' (' + pct + '%)';
                                    }
                                }
                            }
                        }
                    },
                    plugins: [{
                        id: 'centerText',
                        beforeDraw: function (chart) {
                            var width = chart.width;
                            var height = chart.height;
                            var ctx = chart.ctx;
                            ctx.restore();
                            var fontSize = (height / 8).toFixed(0);
                            ctx.font = fontSize + 'px Inter, sans-serif';
                            ctx.textBaseline = 'middle';

                            var total = chart.data.datasets[0].data.reduce(function (a, b) { return a + b; }, 0);
                            var text = total.toString();
                            var textX = Math.round((width - ctx.measureText(text).width) / 2);
                            var textY = height / 2;

                            ctx.fillStyle = '#1E293B';
                            ctx.font = 'bold ' + fontSize + 'px Inter, sans-serif';
                            ctx.fillText(text, textX, textY - 8);

                            ctx.font = '12px Inter, sans-serif';
                            ctx.fillStyle = '#64748B';
                            var label = '设备总数';
                            var labelX = Math.round((width - ctx.measureText(label).width) / 2);
                            ctx.fillText(label, labelX, textY + parseInt(fontSize) + 4);

                            ctx.save();
                        }
                    }]
                });
            }
        }).catch(function () {
            // 静默处理
        });
    }

    /**
     * 加载设备型号分布数据（横向柱状图）
     */
    function loadDeviceModelData() {
        var canvas = document.getElementById('chart-device-model');
        if (!canvas) return;

        window.Api.getDeviceModel(10).then(function (data) {
            var labels = [];
            var values = [];
            var bgColors = [];

            if (data && data.length > 0) {
                // 按数量从高到低排序
                data.sort(function (a, b) { return (b.count || 0) - (a.count || 0); });
                for (var i = 0; i < data.length; i++) {
                    labels.push(data[i].model || data[i].name || 'Unknown');
                    values.push(data[i].count || data[i].value || 0);
                    bgColors.push(i === 0 ? '#0891B2' : '#CBD5E1');
                }
            }

            if (charts.deviceModel) {
                charts.deviceModel.data.labels = labels;
                charts.deviceModel.data.datasets[0].data = values;
                charts.deviceModel.data.datasets[0].backgroundColor = bgColors;
                charts.deviceModel.update();
            } else {
                charts.deviceModel = new Chart(canvas.getContext('2d'), {
                    type: 'bar',
                    data: {
                        labels: labels,
                        datasets: [{
                            data: values,
                            backgroundColor: bgColors,
                            borderRadius: 4,
                            borderSkipped: false
                        }]
                    },
                    options: {
                        indexAxis: 'y',
                        responsive: true,
                        maintainAspectRatio: true,
                        plugins: {
                            legend: { display: false },
                            tooltip: {
                                callbacks: {
                                    label: function (context) {
                                        return '设备数量: ' + context.raw;
                                    }
                                }
                            }
                        },
                        scales: {
                            x: {
                                beginAtZero: true,
                                grid: { display: false },
                                ticks: {
                                    font: { size: 11 },
                                    color: '#64748B'
                                }
                            },
                            y: {
                                grid: { display: false },
                                ticks: {
                                    font: { size: 11 },
                                    color: '#334155'
                                }
                            }
                        }
                    }
                });
            }
        }).catch(function () {
            // 静默处理
        });
    }

    /**
     * 加载设备注册趋势数据（折线图）
     */
    function loadTrendsData() {
        var canvas = document.getElementById('chart-device-trends');
        if (!canvas) return;

        window.Api.getDeviceTrends(currentPeriod).then(function (data) {
            var labels = [];
            var devices = [];
            var users = [];

            if (data && data.length > 0) {
                for (var i = 0; i < data.length; i++) {
                    var item = data[i];
                    labels.push(item.date || item.label || '');
                    devices.push(item.devices || item.new_devices || 0);
                    users.push(item.users || item.new_users || 0);
                }
            }

            if (charts.deviceTrends) {
                charts.deviceTrends.data.labels = labels;
                charts.deviceTrends.data.datasets[0].data = devices;
                charts.deviceTrends.data.datasets[1].data = users;
                charts.deviceTrends.update();
            } else {
                charts.deviceTrends = new Chart(canvas.getContext('2d'), {
                    type: 'line',
                    data: {
                        labels: labels,
                        datasets: [{
                            label: '新增设备',
                            data: devices,
                            borderColor: '#0891B2',
                            backgroundColor: 'rgba(8,145,178,0.1)',
                            borderWidth: 2,
                            pointRadius: 3,
                            pointBackgroundColor: '#0891B2',
                            fill: true,
                            tension: 0.3
                        }, {
                            label: '新增用户',
                            data: users,
                            borderColor: '#22D3EE',
                            backgroundColor: 'rgba(34,211,238,0.1)',
                            borderWidth: 2,
                            pointRadius: 3,
                            pointBackgroundColor: '#22D3EE',
                            borderDash: [5, 5],
                            fill: false,
                            tension: 0.3
                        }]
                    },
                    options: {
                        responsive: true,
                        maintainAspectRatio: true,
                        interaction: {
                            intersect: false,
                            mode: 'index'
                        },
                        plugins: {
                            legend: {
                                position: 'top',
                                labels: {
                                    usePointStyle: true,
                                    padding: 16,
                                    font: { size: 12 }
                                }
                            },
                            tooltip: {
                                mode: 'index',
                                intersect: false
                            }
                        },
                        scales: {
                            x: {
                                grid: { display: false },
                                ticks: {
                                    font: { size: 11 },
                                    color: '#64748B',
                                    maxTicksLimit: 10
                                }
                            },
                            y: {
                                beginAtZero: true,
                                grid: {
                                    color: 'rgba(0,0,0,0.06)'
                                },
                                ticks: {
                                    font: { size: 11 },
                                    color: '#64748B'
                                }
                            }
                        }
                    }
                });
            }
        }).catch(function () {
            // 静默处理
        });
    }

    /**
     * 加载用户统计数据
     */
    function loadUserStatsData() {
        var canvas = document.getElementById('chart-user-stats');
        if (!canvas) return;

        window.Api.getUserStats().then(function (data) {
            // 更新柱状图
            var labels = [];
            var values = [];

            if (data && data.device_distribution && data.device_distribution.length > 0) {
                for (var i = 0; i < data.device_distribution.length; i++) {
                    var item = data.device_distribution[i];
                    labels.push(item.label || item.range || '未知');
                    values.push(item.count || item.value || 0);
                }
            }

            if (charts.userStats) {
                charts.userStats.data.labels = labels;
                charts.userStats.data.datasets[0].data = values;
                charts.userStats.update();
            } else {
                charts.userStats = new Chart(canvas.getContext('2d'), {
                    type: 'bar',
                    data: {
                        labels: labels,
                        datasets: [{
                            data: values,
                            backgroundColor: '#0891B2',
                            borderRadius: 4,
                            borderSkipped: false
                        }]
                    },
                    options: {
                        responsive: true,
                        maintainAspectRatio: true,
                        plugins: {
                            legend: { display: false },
                            tooltip: {
                                callbacks: {
                                    label: function (context) {
                                        return '用户数量: ' + context.raw;
                                    }
                                }
                            }
                        },
                        scales: {
                            x: {
                                grid: { display: false },
                                ticks: {
                                    font: { size: 11 },
                                    color: '#334155'
                                }
                            },
                            y: {
                                beginAtZero: true,
                                grid: {
                                    color: 'rgba(0,0,0,0.06)'
                                },
                                ticks: {
                                    font: { size: 11 },
                                    color: '#64748B'
                                }
                            }
                        }
                    }
                });
            }

            // 更新关键指标
            updateMetricItem('metric-device-per-user', data.avg_devices_per_user, '台');
            updateMetricItem('metric-most-devices', data.most_devices_user, null, data.most_devices_count);
            updateMetricItem('metric-quant-ratio', data.quant_device_ratio, '%');
            updateMetricItem('metric-online-rate', data.online_rate, '%');
        }).catch(function () {
            // 静默处理
        });
    }

    /**
     * 更新关键指标项
     */
    function updateMetricItem(elementId, value, unit, subValue) {
        var el = document.getElementById(elementId);
        if (!el) return;

        if (subValue !== undefined && subValue !== null) {
            el.innerHTML = '<div>' + (value || '-') + '</div><div style="font-size:11px;color:#64748B;font-weight:400;">' + subValue + ' 台设备</div>';
        } else if (value !== undefined && value !== null) {
            el.textContent = value + (unit || '');
        } else {
            el.textContent = '-';
        }
    }

    return {
        init: init,
        loadAllData: loadAllData
    };
})();
