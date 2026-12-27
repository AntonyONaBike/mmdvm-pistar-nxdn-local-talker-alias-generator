Installation (Pi-Star)

Allow 20–30 minutes for the first build. The Pi-Star needs internet access.
Replace `yourhost` with your hotspot name or IP address.

Choose **one** way to get the installer:

- **Option A – git clone:** download directly on the Pi-Star.
- **Option B – local copy:** copy the file from your computer.

Then continue with step 2.

## 1. Get the installer

### Option A – git clone

Run on your computer to log in:

```bash
ssh -o ServerAliveInterval=60 pi-star@yourhost.local
```

Then on the Pi-Star:

```bash
rpi-rw
cd ~
git clone https://github.com/AntonyONaBike/mmdvm-pistar-nxdn-local-talker-alias-generator.git
cp ~/mmdvm-pistar-nxdn-local-talker-alias-generator/nxdn_alias_patch.py /home/pi-star/
```

Already cloned earlier? Update instead of cloning again:

```bash
rpi-rw
cd ~/mmdvm-pistar-nxdn-local-talker-alias-generator
git pull
cp nxdn_alias_patch.py /home/pi-star/
```

### Option B – local copy

On your computer, in the folder containing `nxdn_alias_patch.py`:

```bash
scp nxdn_alias_patch.py pi-star@yourhost.local:/tmp/
ssh -o ServerAliveInterval=60 pi-star@yourhost.local
```

Then on the Pi-Star:

```bash
rpi-rw
cp /tmp/nxdn_alias_patch.py /home/pi-star/
```

## 2. Run the installer in the background

On the Pi-Star (same for both options):

```bash
rpi-rw
sudo -v
sudo nohup python3 -u /home/pi-star/nxdn_alias_patch.py > /tmp/nxdn.log 2>&1 &
tail -f /tmp/nxdn.log
```

`Ctrl+C` closes only the log view. The build survives an SSH disconnect.

While it runs:

- Do not reboot.
- Do not use "Apply Changes" or "Update" in the dashboard.
- Do not start a second copy (check with `pgrep -af nxdn_alias_patch`).

Results:

- `Done.` means the patch is installed.
- If the new binary does not start, the original is restored.
- For other errors run `tail -n 30 /tmp/nxdn.log`.
- An interrupted build resumes when you run it again.

If your build needs a different Makefile (e.g. OLED), add `--makefile <name>` after the script name.

To stop the installer:

```bash
sudo pkill -f nxdn_alias_patch.py
```

## 3. Test

Transmit from the NXDN network for at least 10 seconds, then:

```bash
grep "Talker Alias" /var/log/pi-star/MMDVM-$(date -u +%F).log
```

Your radio must have Over-the-Air Alias enabled and the source ID must be in `NXDN.csv`.

## 4. Is the patch still there?

```bash
grep -q "Talker Alias for ID" /usr/local/bin/MMDVMHost && echo "PATCHED" || echo "NOT PATCHED"
lsattr /usr/local/bin/MMDVMHost    # "i" = updates blocked
```

## 5. Update lock

The installer locks `MMDVMHost` so that Pi-Star updates cannot overwrite it.
You will not receive MMDVMHost fixes while it is locked, and an update may report an error.

Before a full upgrade, unlock:

```bash
rpi-rw
sudo python3 /home/pi-star/nxdn_alias_patch.py --unlock   # or: sudo chattr -i /usr/local/bin/MMDVMHost
```

Then upgrade:

```bash
sudo pistar-upgrade
```

After the upgrade, run the installer again (step 2).

To lock again manually:

```bash
rpi-rw
sudo python3 /home/pi-star/nxdn_alias_patch.py --lock
rpi-ro
```

## 6. Uninstall

```bash
rpi-rw
sudo python3 /home/pi-star/nxdn_alias_patch.py --restore
rpi-ro
```

If you updated while unlocked, do not use `--restore`: the backup may be older than your current binary.
