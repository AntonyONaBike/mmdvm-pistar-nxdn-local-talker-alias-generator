#!/usr/bin/env python3
"""NXDN Talker Alias installer for MMDVMHost on Pi-Star (build takes 20-30 min).

  sudo python3 nxdn_alias_patch.py             build and install
  sudo python3 nxdn_alias_patch.py --check     build only, install nothing
  sudo python3 nxdn_alias_patch.py --restore   restore the original MMDVMHost
  sudo python3 nxdn_alias_patch.py --clean     re-download sources and build
  sudo python3 nxdn_alias_patch.py --lock      block MMDVMHost updates
  sudo python3 nxdn_alias_patch.py --unlock    allow MMDVMHost updates

After a successful install MMDVMHost is locked (chattr +i).
--restore removes the lock and restores the original.
"""
import argparse, os, re, shutil, subprocess, sys, threading, time

BINARY = "/usr/local/bin/MMDVMHost"
BACKUP = BINARY + ".orig-nxdn"
WORKDIR = "/home/pi-star/nxdn-build"
SERVICE = "mmdvmhost.service"
GUARDS = ["pistar-watchdog.timer", "pistar-watchdog.service", "mmdvmhost.timer"]

HEADER = r'''#if !defined(NXDNTALKERALIAS_H)
#define NXDNTALKERALIAS_H

#include "NXDNDefines.h"
#include "NXDNSACCH.h"
#include "NXDNLookup.h"
#include "Log.h"

#include <chrono>
#include <cctype>
#include <cstring>
#include <string>
#include <vector>

// ================= BYTES TO ADJUST AFTER dsd-fme CAPTURES =================
// KENWOOD: 3F 68 82 04 SN a b c d   (SN: segment number | segment count)
static const unsigned char KW_MSG_TYPE   = 0x3FU;   // Message Type (PROP_FORM)
static const unsigned char KW_VENDOR_ID  = 0x68U;   // Vendor ID (MFID)
static const unsigned char KW_SUBTYPE_1  = 0x82U;   // Sub-type, bajt 1
static const unsigned char KW_SUBTYPE_2  = 0x04U;   // Sub-type, bajt 2
static const unsigned int  KW_SEGMENTS   = 4U;      // 14 characters + 2 checksum bytes

// ICOM/ARIB: EXPERIMENTAL. Only known: type E7, 6 bytes/segment, CRC-32.
// SN position, last byte and CRC-32 variant are ASSUMPTIONS.
static const bool          IC_ENABLED    = true;
static const unsigned char IC_MSG_TYPE   = 0xE7U;   // Message Type
static const unsigned char IC_FILL       = 0x00U;   // 9th byte
static inline unsigned char icSN(unsigned int seg, unsigned int total) { return (seg << 4) | total; }
// ===========================================================================

class CNXDNTalkerAlias {
public:
	// Called right before sacch.encode() for network frames
	void process(CNXDNSACCH& sacch, CNXDNLookup* lookup)
	{
		auto now = std::chrono::steady_clock::now();
		if (now - m_last > std::chrono::milliseconds(1000))
			reset();
		m_last = now;

		unsigned char part;
		switch (sacch.getStructure()) {
		case NXDN_SR_1_4: part = 0U; break;
		case NXDN_SR_2_4: part = 1U; break;
		case NXDN_SR_3_4: part = 2U; break;
		case NXDN_SR_4_4: part = 3U; break;
		default: return;
		}

		// Lost frame or non-superframe frame: leave untouched
		if (part != 0U && part != m_next) { m_next = 0U; m_replace = false; return; }
		m_next = (part + 1U) % 4U;

		unsigned char in[3U] = {0x00U, 0x00U, 0x00U};
		sacch.getData(in);

		if (part == 0U) {
			::memset(m_rx, 0x00U, sizeof(m_rx));
			// Only VCALL superframes are replaced; other messages pass unchanged
			m_isVCall = (in[0U] & 0x3FU) == 0x01U;
			// Every other superframe is the original VCALL (late entry)
			m_replace = m_isVCall && !m_messages.empty() && (m_count % 2U) == 1U;
			if (m_isVCall)
				m_count++;
		}

		for (unsigned int i = 0U; i < 18U; i++)
			setBit(m_rx, part * 18U + i, getBit(in, i));

		if (m_replace) {
			unsigned char out[3U] = {0x00U, 0x00U, 0x00U};
			for (unsigned int i = 0U; i < 18U; i++)
				setBit(out, i, getBit(m_messages[m_index].data(), part * 18U + i));
			sacch.setData(out);
			if (part == 3U)
				m_index = (m_index + 1U) % m_messages.size();
		}

		if (part == 3U && m_isVCall) {
			unsigned int srcId = (m_rx[3U] << 8) | m_rx[4U];
			if (srcId != 0U && srcId != m_srcId)
				build(srcId, lookup);
		}
	}

private:
	typedef std::vector<unsigned char> Message;

	std::vector<Message> m_messages;
	std::chrono::steady_clock::time_point m_last;
	unsigned char m_rx[9U] = {0};
	unsigned int  m_srcId = 0U;
	unsigned int  m_count = 0U;
	size_t        m_index = 0U;
	unsigned char m_next = 0U;
	bool          m_isVCall = false;
	bool          m_replace = false;

	void reset()
	{
		m_messages.clear();
		m_srcId = 0U; m_count = 0U; m_index = 0U; m_next = 0U;
		m_isVCall = false; m_replace = false;
	}

	static bool getBit(const unsigned char* p, unsigned int i) { return (p[i >> 3] & (0x80U >> (i & 7U))) != 0U; }
	static void setBit(unsigned char* p, unsigned int i, bool b) { if (b) p[i >> 3] |= 0x80U >> (i & 7U); }

	static unsigned int crc32(const Message& d, size_t len)   // CRC-32/MPEG-2 (assumption)
	{
		unsigned int crc = 0xFFFFFFFFU;
		for (size_t i = 0U; i < len; i++) {
			crc ^= (unsigned int)d[i] << 24;
			for (int b = 0; b < 8; b++)
				crc = (crc & 0x80000000U) ? (crc << 1) ^ 0x04C11DB7U : crc << 1;
		}
		return crc;
	}

	void build(unsigned int srcId, CNXDNLookup* lookup)
	{
		m_srcId = srcId; m_index = 0U; m_count = 0U;
		m_messages.clear();
		if (lookup == nullptr)
			return;

		std::string call = lookup->find(srcId);
		call = call.substr(0U, call.find_first_of(" ,\t\r\n"));
		bool letter = false;
		for (char c : call)
			letter = letter || ::isalpha((unsigned char)c);
		if (!letter)            // not in NXDN.csv: find() returns just the number
			return;
		if (call.size() > 7U)
			call.resize(7U);

		// Kenwood: zero-padded text + 16-bit byte sum (big-endian)
		Message kw(KW_SEGMENTS * 4U, 0x00U);
		unsigned int sum = 0U;
		for (size_t i = 0U; i < call.size(); i++) { kw[i] = call[i]; sum += kw[i]; }
		kw[kw.size() - 2U] = sum >> 8;
		kw[kw.size() - 1U] = sum & 0xFFU;
		for (unsigned int s = 0U; s < KW_SEGMENTS; s++) {
			Message m = {KW_MSG_TYPE, KW_VENDOR_ID, KW_SUBTYPE_1, KW_SUBTYPE_2,
			             (unsigned char)(((s + 1U) << 4) | KW_SEGMENTS)};
			m.insert(m.end(), kw.begin() + s * 4U, kw.begin() + s * 4U + 4U);
			m_messages.push_back(m);
		}

		if (IC_ENABLED) {
			unsigned int total = (call.size() + 4U + 5U) / 6U;   // text + CRC-32
			Message ic(total * 6U, 0x00U);
			::memcpy(ic.data(), call.data(), call.size());
			unsigned int crc = crc32(ic, ic.size() - 4U);
			for (unsigned int i = 0U; i < 4U; i++)
				ic[ic.size() - 4U + i] = (crc >> (24U - 8U * i)) & 0xFFU;
			for (unsigned int s = 0U; s < total; s++) {
				Message m = {IC_MSG_TYPE, icSN(s + 1U, total)};
				m.insert(m.end(), ic.begin() + s * 6U, ic.begin() + s * 6U + 6U);
				m.push_back(IC_FILL);
				m_messages.push_back(m);
			}
		}

		LogMessage("NXDN, Talker Alias for ID %u: %s", srcId, call.c_str());
	}
};

#endif
'''


def run(cmd, check=True, **kw):
    print("+", " ".join(cmd))
    return subprocess.run(cmd, check=check, universal_newlines=True, **kw)


def remount(mode):
    # rpi-rw / rpi-ro are shell aliases, invisible to Python
    for mp in ("/", "/boot"):
        if os.path.ismount(mp):
            run(["mount", "-o", "remount," + mode, mp], check=False)


def services(action):
    if action == "stop":
        for unit in GUARDS + [SERVICE]:
            run(["systemctl", "stop", unit], check=False)
    else:
        run(["systemctl", "start", SERVICE], check=False)
        for unit in GUARDS:
            if unit.endswith(".timer"):
                run(["systemctl", "start", unit], check=False)


def installed_commit():
    out = run([BINARY, "-v"], check=False, stdout=subprocess.PIPE,
              stderr=subprocess.STDOUT).stdout
    print(out.strip())
    m = re.search(r"git #\s*([0-9a-fA-F]{7,40})", out)
    return m.group(1) if m else None


def patch(src):
    path = os.path.join(src, "NXDNControl.cpp")
    with open(path, encoding="latin-1") as f:
        code = f.read()
    start = code.find("void CNXDNControl::writeNetwork()")
    if start < 0 or "m_lookup" not in code:
        sys.exit("Unsupported source version (no writeNetwork() or m_lookup). Nothing changed.")
    end = code.find("\n}", start)
    body = code[start:end]
    body, count = re.subn(
        r"^([ \t]*)(sacch\.setRaw\(netData \+ 1U\);\s*sacch\.setRAN\(m_ran\);)",
        r"\1\2\n\1s_talkerAlias.process(sacch, m_lookup);",
        body, flags=re.M)
    if count != 1:
        sys.exit("Patch location not found. Nothing changed.")
    code = (code[:start] + body + code[end:])
    first = code.index("#include")
    code = code[:first] + '#include "NXDNTalkerAlias.h"\n' + code[first:]
    code = code.replace("void CNXDNControl::writeNetwork()",
                        "static CNXDNTalkerAlias s_talkerAlias;\n\nvoid CNXDNControl::writeNetwork()")
    with open(path, "w", encoding="latin-1") as f:
        f.write(code)
    with open(os.path.join(src, "NXDNTalkerAlias.h"), "w", encoding="utf-8") as f:
        f.write(HEADER)
    print("Patch applied, locations:", count)


def fix_user(src):
    # Pi-Star runs MMDVMHost as root; without this: "unable to open the log file"
    path = os.path.join(src, "MMDVMHost.cpp")
    with open(path, encoding="latin-1") as f:
        code = f.read()
    old = "if (getuid() == 0) {"
    if code.count(old) != 1:
        sys.exit("Unsupported MMDVMHost.cpp (getuid). Nothing installed.")
    with open(path, "w", encoding="latin-1") as f:
        f.write(code.replace(old, "if (false) {"))


def keep_writable(stop):
    # Pi-Star may switch back to read-only during a long build
    while not stop.wait(5):
        subprocess.run(["mount", "-o", "remount,rw", "/"],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def running():
    return subprocess.run(["pgrep", "-x", "MMDVMHost"],
                          stdout=subprocess.DEVNULL).returncode == 0


def build(args):
    commit = args.ref or installed_commit()
    if not commit:
        sys.exit("Cannot read the binary version. Use --ref <commit>.")
    src = os.path.join(WORKDIR, "MMDVMHost")
    if args.clean:
        shutil.rmtree(src, ignore_errors=True)
    os.makedirs(WORKDIR, exist_ok=True)
    if not os.path.isdir(os.path.join(src, ".git")):
        shutil.rmtree(src, ignore_errors=True)
        run(["git", "clone", args.repo, src])
    # revert earlier patches; compiled objects are kept
    run(["git", "-C", src, "checkout", "--", "."], check=False)
    if run(["git", "-C", src, "checkout", commit], check=False).returncode:
        sys.exit("Commit not found in the repository. Use --clean with the right --repo.")
    fix_user(src)
    patch(src)
    run(["make", "-C", src, "-f", args.makefile, "-j1", "MMDVMHost"])
    return os.path.join(src, "MMDVMHost")


def install(new):
    tmp = BINARY + ".new"
    shutil.copy2(new, tmp)
    os.chmod(tmp, 0o755)
    os.replace(tmp, BINARY)


def lock(on):
    ok = run(["chattr", "+i" if on else "-i", BINARY], check=False).returncode == 0
    if not ok:
        print("WARNING: could not " + ("set" if on else "remove") + " the lock!")
    elif on:
        print("MMDVMHost updates blocked. Undo with --unlock")
    else:
        print("Lock removed, Pi-Star can update MMDVMHost.")
    return ok


def healthy():
    time.sleep(20)
    return running()


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--repo", default="https://github.com/g4klx/MMDVMHost.git")
    p.add_argument("--ref", help="commit/tag instead of the binary's version")
    p.add_argument("--makefile", default="Makefile", help="e.g. Makefile.Pi.OLED")
    p.add_argument("--check", action="store_true")
    p.add_argument("--restore", action="store_true")
    p.add_argument("--clean", action="store_true")
    p.add_argument("--lock", action="store_true")
    p.add_argument("--unlock", action="store_true")
    args = p.parse_args()
    if os.geteuid() != 0:
        sys.exit("Run with sudo.")

    remount("rw")
    stop = threading.Event()
    keeper = threading.Thread(target=keep_writable, args=(stop,), daemon=True)
    keeper.start()
    try:
        if args.unlock:
            lock(False)
            return
        if args.lock:
            current = run([BINARY, "-v"], check=False, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT).stdout
            if "_PS4" in current:
                sys.exit("This is the stock Pi-Star binary, no patch. Not locking.")
            lock(True)
            return
        if args.restore:
            if not os.path.exists(BACKUP):
                sys.exit("No backup: " + BACKUP)
            lock(False)
            services("stop")
            try:
                install(BACKUP)
            finally:
                services("start")
            return
        # Build before stopping the service: a failed build breaks nothing
        new = build(args)
        if args.check:
            print("Build OK:", new)
            return
        services("stop")
        try:
            # stock Pi-Star version contains "_PS4": refresh the backup then
            current = run([BINARY, "-v"], check=False, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT).stdout
            if "_PS4" in current or not os.path.exists(BACKUP):
                shutil.copy2(BINARY, BACKUP)
            lock(False)       # locked by a previous install
            install(new)
        finally:
            services("start")
        if not healthy():
            print("New binary does not run, restoring the backup.")
            services("stop")
            install(BACKUP)
            services("start")
            sys.exit(1)
        lock(True)
        print("Done.")
    finally:
        stop.set()
        keeper.join()
        os.sync()
        remount("ro")


if __name__ == "__main__":
    main()
