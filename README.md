# QP2P VM Booster (Electron + Bootstrap + Python)

This app now uses a **popular public peer feed** (not local peer files) and prioritizes **popular peers** for boosting.

## Easy flow

1. Install
2. Open desktop app
3. Type VM name
4. Click boot
5. (Optional) Boot existing VM from dropdown

## Requirements

- Node.js 20+
- Python 3.10+
- `qemu-system-x86_64`
- `qemu-img`

## Install & run

```bash
npm install
npm start
```

## Public peers

By default, peer discovery loads from:

- `https://raw.githubusercontent.com/ngosang/trackerslist/master/trackers_best.txt`

The app caches successful fetches to:

- `~/.qp2p/peers_cache.json`

If the feed is temporarily unavailable, cached peers are used.

## Bootstrap desktop UI

- Create New VM card (name + ISO + boot)
- Boot Existing VM card (select + boot)
- Peers panel
- Activity panel

## Python commands used by UI

- `python3 p2p_vm_booster.py create --name ... --iso ...`
- `python3 p2p_vm_booster.py list --json`
- `python3 p2p_vm_booster.py boot --vm-id ...`
- `python3 p2p_vm_booster.py peers`
