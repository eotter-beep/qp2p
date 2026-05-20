const vmName = document.getElementById('vmName');
const isoPath = document.getElementById('isoPath');
const pickBtn = document.getElementById('pickBtn');
const createBtn = document.getElementById('createBtn');
const refreshPeers = document.getElementById('refreshPeers');
const peersOut = document.getElementById('peersOut');
const activity = document.getElementById('activity');
const vmSelect = document.getElementById('vmSelect');
const refreshVms = document.getElementById('refreshVms');
const bootExistingBtn = document.getElementById('bootExistingBtn');
const legacyMode = document.getElementById('legacyMode');

function log(msg) { activity.textContent = `[${new Date().toISOString()}] ${msg}\n` + activity.textContent; }

async function refreshVmList() {
  const r = await window.qp2p.listVms();
  if (r.code !== 0) return log(`VM list failed: ${r.stderr || r.stdout}`);
  let vms = [];
  try { vms = JSON.parse(r.stdout || '[]'); } catch { log('Invalid VM list JSON'); }
  vmSelect.innerHTML = '';
  if (!vms.length) {
    vmSelect.innerHTML = '<option value="">No existing VMs</option>';
    return;
  }
  for (const vm of vms) {
    const option = document.createElement('option');
    option.value = vm.vm_id;
    option.textContent = `${vm.name} (${vm.vm_id.slice(0,8)})`;
    vmSelect.appendChild(option);
  }
}

pickBtn.onclick = async () => { const p = await window.qp2p.pickIso(); if (p) isoPath.value = p; };
refreshPeers.onclick = async () => {
  const r = await window.qp2p.listPeers();
  peersOut.textContent = (r.stdout || '') + (r.stderr ? `\nERR:\n${r.stderr}` : '');
  log(`Peer refresh exit code: ${r.code}`);
};
createBtn.onclick = async () => {
  if (!vmName.value.trim() || !isoPath.value.trim()) return log('Name and ISO path are required.');
  log(`Booting new VM ${vmName.value.trim()}...`);
  const r = await window.qp2p.createVm({ name: vmName.value.trim(), iso: isoPath.value.trim(), legacy: !!legacyMode.checked });
  log(`create-vm exit code: ${r.code}`);
  if (r.stdout) log(r.stdout.trim());
  if (r.stderr) log(`ERR: ${r.stderr.trim()}`);
  await refreshVmList();
};
refreshVms.onclick = refreshVmList;
bootExistingBtn.onclick = async () => {
  const vm_id = vmSelect.value;
  if (!vm_id) return log('No VM selected.');
  log(`Booting existing VM ${vm_id}...`);
  const r = await window.qp2p.bootVm({ vm_id });
  log(`boot-vm exit code: ${r.code}`);
  if (r.stdout) log(r.stdout.trim());
  if (r.stderr) log(`ERR: ${r.stderr.trim()}`);
};

refreshPeers.click();
refreshVmList();
