const rows = document.querySelector('#device-rows');
const dialog = document.querySelector('#device-dialog');

async function api(path, options) {
  const response = await fetch(path, options);
  if (!response.ok) {
    const body = await response.text();
    throw new Error(body || `Request failed: ${response.status}`);
  }
  return response.status === 204 ? null : response.json();
}

function escapeHtml(value) {
  const span = document.createElement('span');
  span.textContent = value ?? '';
  return span.innerHTML;
}

function toast(message) {
  const element = document.querySelector('#toast');
  element.textContent = message;
  element.classList.add('show');
  window.clearTimeout(toast.timer);
  toast.timer = window.setTimeout(() => element.classList.remove('show'), 2600);
}

async function loadDiscovery() {
  const [arp, mappings, hosts, events] = await Promise.all([
    api('/api/arp'), api('/api/port-mappings'), api('/api/hosts'), api('/api/events'),
  ]);
  document.querySelector('#arp-rows').innerHTML = arp.map(row => `
    <tr><td>${escapeHtml(row.ip_address)}</td><td><code>${escapeHtml(row.mac_address)}</code></td><td>${escapeHtml(row.interface_name || '-')}</td><td>${escapeHtml(row.hostname || '-')}</td><td>${escapeHtml(row.arp_type)}</td></tr>
  `).join('') || '<tr><td colspan="5" class="empty">No ARP records</td></tr>';
  document.querySelector('#mapping-rows').innerHTML = mappings.map(row => `
    <tr><td><strong>${escapeHtml(row.device_name)}</strong></td><td>${escapeHtml(row.interface_name || row.if_index || '-')}</td><td><code>${escapeHtml(row.mac_address)}</code></td><td>${escapeHtml(row.ip_address || '-')}</td><td>${escapeHtml(row.hostname || '-')}</td><td>${escapeHtml(row.vlan_id || '-')}</td></tr>
  `).join('') || '<tr><td colspan="6" class="empty">No port mappings</td></tr>';
  document.querySelector('#host-count').textContent = `${hosts.length} hosts`;
  document.querySelector('#host-rows').innerHTML = hosts.map(row => `
    <tr><td><strong>${escapeHtml(row.ip_address)}</strong></td><td>${escapeHtml(row.hostname || '-')}</td><td><code>${escapeHtml(row.mac_address || '-')}</code></td><td>${escapeHtml(row.scan_source || '-')}</td><td>${escapeHtml(row.open_ports.map(port => `${port.port}/${port.service || port.protocol}`).join(', ') || '-')}</td></tr>
  `).join('') || '<tr><td colspan="5" class="empty">No scanned hosts</td></tr>';
  document.querySelector('#event-rows').innerHTML = events.map(row => `
    <tr><td>${escapeHtml(row.created_at)}</td><td><span class="event-${escapeHtml(row.severity)}">${escapeHtml(row.event_type)}</span></td><td>${escapeHtml(row.switch_name || '-')} / ${escapeHtml(row.port_name || '-')}</td><td>${escapeHtml(row.ip_address || '-')}</td><td><code>${escapeHtml(row.mac_address || '-')}</code></td><td>${escapeHtml(row.hostname || '-')}</td><td>${escapeHtml(row.message)}</td></tr>
  `).join('') || '<tr><td colspan="7" class="empty">No switch events</td></tr>';
}

async function loadScheduler() {
  try {
    const [settings, jobs] = await Promise.all([
      api('/api/scheduler'), api('/api/discovery/jobs'),
    ]);
    document.querySelector('#scheduler-enabled').checked = settings.enabled;
    document.querySelector('#scheduler-interval').value = settings.interval_minutes;
    document.querySelector('#scheduler-status').textContent = settings.enabled
      ? `Every ${settings.interval_minutes} min${settings.last_run ? ` · last ${settings.last_run}` : ''}`
      : 'Disabled';
    document.querySelector('#discovery-job-rows').innerHTML = jobs.map(job => `
      <tr><td>${escapeHtml(job.device_name || '-')}</td><td><span class="status ${escapeHtml(job.status)}">${escapeHtml(job.status)}</span></td><td>${escapeHtml(job.message || '-')}</td><td>${escapeHtml(job.finished_at || '-')}</td></tr>
    `).join('') || '<tr><td colspan="4" class="empty">No discovery jobs</td></tr>';
  } catch (error) { toast(error.message); }
}

async function load() {
  try {
    const [devices, topology, summary] = await Promise.all([
      api('/api/devices'), api('/api/topology'), api('/api/summary'),
    ]);
    document.querySelector('#total').textContent = summary.devices;
    document.querySelector('#online').textContent = summary.online;
    document.querySelector('#interface-count').textContent = summary.interfaces;
    document.querySelector('#links').textContent = summary.links;
    document.querySelector('#last-update').textContent = `Updated ${new Date().toLocaleTimeString([], {hour: '2-digit', minute: '2-digit'})}`;

    rows.innerHTML = devices.map(device => `
      <tr>
        <td><strong>${escapeHtml(device.sys_name || device.name)}</strong></td>
        <td>${escapeHtml(device.host)}</td>
        <td>${escapeHtml(device.vendor)}</td>
        <td><span class="status ${escapeHtml(device.status)}">${escapeHtml(device.status)}</span></td>
        <td><div class="row-actions">
          <button class="icon-button" data-discover="${device.id}">Discover</button>
          <button class="icon-button danger" data-delete="${device.id}">Delete</button>
        </div></td>
      </tr>`).join('') || '<tr><td colspan="5" class="empty">No devices registered</td></tr>';

    const selector = document.querySelector('#metric-device');
    const selected = selector.value;
    selector.innerHTML = devices.map(device => `<option value="${device.id}">${escapeHtml(device.sys_name || device.name)}</option>`).join('');
    if (selected && devices.some(device => String(device.id) === selected)) selector.value = selected;
    drawTopology(topology);
    await Promise.all([loadDiscovery(), loadScheduler()]);
    if (devices.length) await drawTraffic(Number(selector.value));
  } catch (error) {
    toast(error.message);
  }
}

function drawTopology(topology) {
  const canvas = document.querySelector('#topology-canvas');
  const context = canvas.getContext('2d');
  const width = canvas.width;
  const height = canvas.height;
  context.clearRect(0, 0, width, height);
  const count = topology.devices.length;
  if (!count) {
    context.fillStyle = '#7b8981'; context.font = '14px Aptos, Segoe UI'; context.textAlign = 'left';
    context.fillText('Add a device or load demo inventory.', 30, 38); return;
  }

  const positions = topology.devices.map((device, index) => {
    if (count === 1) return { device, x: width / 2, y: height / 2 };
    const angle = (Math.PI * 2 * index / count) - Math.PI / 2;
    const radiusX = Math.min(width * .38, 330);
    const radiusY = Math.min(height * .36, 125);
    return { device, x: width / 2 + Math.cos(angle) * radiusX, y: height / 2 + Math.sin(angle) * radiusY };
  });

  context.strokeStyle = '#bdcbbf'; context.lineWidth = 2;
  topology.links.forEach(link => {
    const source = positions.find(item => item.device.id === link.source_device_id);
    const target = positions.find(item => item.device.id === link.target_device_id);
    if (source && target) {
      context.beginPath(); context.moveTo(source.x, source.y); context.lineTo(target.x, target.y); context.stroke();
      const middleX = (source.x + target.x) / 2;
      const middleY = (source.y + target.y) / 2;
      context.fillStyle = '#75867c'; context.font = '10px Aptos, Segoe UI'; context.textAlign = 'center';
      context.fillText(link.protocol, middleX, middleY - 7);
    }
  });

  positions.forEach(({ device, x, y }) => {
    context.beginPath(); context.arc(x, y, 28, 0, Math.PI * 2);
    context.fillStyle = device.status === 'online' ? '#19704a' : '#8e9a93'; context.fill();
    context.strokeStyle = '#fff'; context.lineWidth = 3; context.stroke();
    context.fillStyle = '#fff'; context.font = 'bold 10px Aptos, Segoe UI'; context.textAlign = 'center';
    context.fillText(device.name.slice(0, 11).toUpperCase(), x, y + 3);
    context.fillStyle = '#52635a'; context.font = '11px Aptos, Segoe UI';
    context.fillText(device.host, x, y + 43);
  });
}

async function drawTraffic(deviceId) {
  if (!deviceId) return;
  let metrics = [];
  try { metrics = await api(`/api/devices/${deviceId}/metrics?limit=30`); } catch (_) { return; }
  const canvas = document.querySelector('#traffic-chart');
  const context = canvas.getContext('2d');
  const width = canvas.width;
  const height = canvas.height;
  context.clearRect(0, 0, width, height);
  context.fillStyle = '#f9fbf9'; context.fillRect(0, 0, width, height);

  context.strokeStyle = '#e8eee9'; context.lineWidth = 1;
  for (let line = 1; line <= 4; line++) {
    const y = 20 + (height - 50) * line / 5;
    context.beginPath(); context.moveTo(38, y); context.lineTo(width - 18, y); context.stroke();
  }
  if (!metrics.length) {
    context.fillStyle = '#7b8981'; context.font = '13px Aptos, Segoe UI'; context.textAlign = 'left';
    context.fillText('Run discovery to collect interface counters.', 38, 38); return;
  }

  const inbound = metrics.map(point => point.in_octets);
  const outbound = metrics.map(point => point.out_octets);
  const max = Math.max(...inbound, ...outbound, 1);
  const plotWidth = width - 56;
  const plotHeight = height - 50;

  function line(values, color, offset) {
    context.beginPath(); context.strokeStyle = color; context.lineWidth = 2.5;
    values.forEach((value, index) => {
      const x = 38 + (plotWidth * index / Math.max(values.length - 1, 1));
      const y = 18 + plotHeight - (value / max * (plotHeight - 12));
      if (index === 0) context.moveTo(x, y + offset); else context.lineTo(x, y + offset);
    });
    context.stroke();
  }
  line(inbound, '#3d8b66', 0);
  line(outbound, '#b7ca71', 0);
}

document.querySelector('#open-dialog').addEventListener('click', () => dialog.showModal());
document.querySelector('#close-dialog').addEventListener('click', () => dialog.close());
document.querySelector('#cancel-dialog').addEventListener('click', () => dialog.close());
document.querySelector('#device-form').addEventListener('submit', async event => {
  event.preventDefault();
  const data = Object.fromEntries(new FormData(event.currentTarget));
  try {
    await api('/api/devices', { method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(data) });
    event.currentTarget.reset(); dialog.close(); toast('Device added'); await load();
  } catch (error) { toast(error.message); }
});

document.querySelector('#scan-form').addEventListener('submit', async event => {
  event.preventDefault();
  const data = Object.fromEntries(new FormData(event.currentTarget));
  document.querySelector('#scan-status').textContent = 'Scanning...';
  try {
    const result = await api('/api/scan/network', { method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(data) });
    document.querySelector('#scan-status').textContent = `${result.discovered} hosts found`;
    toast(`Network scan completed: ${result.discovered} hosts`);
    await loadDiscovery();
  } catch (error) {
    document.querySelector('#scan-status').textContent = 'Failed';
    toast(error.message);
  }
});

document.querySelector('#collect-arp').addEventListener('click', async () => {
  try {
    const result = await api('/api/arp/collect', { method: 'POST' });
    toast(`Collected ${result.count} ARP entries`);
    await loadDiscovery();
  } catch (error) { toast(error.message); }
});

document.querySelector('#scheduler-form').addEventListener('submit', async event => {
  event.preventDefault();
  const enabled = document.querySelector('#scheduler-enabled').checked;
  const interval_minutes = Number(document.querySelector('#scheduler-interval').value);
  try {
    await api('/api/scheduler', { method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({ enabled, interval_minutes }) });
    toast('Scheduler settings saved');
    await loadScheduler();
  } catch (error) { toast(error.message); }
});

document.querySelector('#scheduler-run-now').addEventListener('click', async () => {
  try {
    const result = await api('/api/scheduler/run-now', { method: 'POST' });
    toast(result.count ? `Polled ${result.count} real devices` : result.reason || 'No devices polled');
    await loadScheduler();
  } catch (error) { toast(error.message); }
});

document.querySelector('#load-demo').addEventListener('click', async () => {
  try {
    const result = await api('/api/demo', { method: 'POST' });
    toast(`Demo loaded: ${result.loaded} devices, ${result.interfaces} interfaces`);
    await load();
  } catch (error) { toast(error.message); }
});

document.querySelector('#discover-all').addEventListener('click', async () => {
  try {
    const result = await api('/api/devices/discover-all', { method: 'POST' });
    toast(result.count ? `Queued discovery for ${result.count} devices` : 'No devices to discover');
  } catch (error) { toast(error.message); }
});

document.querySelector('#metric-device').addEventListener('change', event => drawTraffic(Number(event.target.value)));

rows.addEventListener('click', async event => {
  const button = event.target.closest('button');
  if (!button) return;
  try {
    if (button.dataset.delete) {
      await api(`/api/devices/${button.dataset.delete}`, { method: 'DELETE' });
      toast('Device deleted');
    }
    if (button.dataset.discover) {
      await api(`/api/devices/${button.dataset.discover}/discover`, { method: 'POST' });
      toast('Discovery completed');
    }
    await load();
  } catch (error) { toast(error.message); }
});

load();
