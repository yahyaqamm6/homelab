#!/usr/bin/env python3
"""
vmtype: types text into a Proxmox VM through the QEMU keyboard (qm sendkey).

Why it exists: typing into the browser console (noVNC) garbled every Shift character
($ became 4, | became \\), which made PowerShell impossible to use. Sending keys through
the hypervisor handles Shift correctly.

usage: vmtype <vmid> "text" [--enter]
"""
import subprocess
import sys

vmid, text = sys.argv[1], sys.argv[2]
plain = {' ': 'spc', '-': 'minus', '=': 'equal', '[': 'bracket_left', ']': 'bracket_right', ';': 'semicolon',
         "'": 'apostrophe', '`': 'grave_accent', '\\': 'backslash', ',': 'comma', '.': 'dot', '/': 'slash', '\t': 'tab'}
shifted = {'_': 'minus', '+': 'equal', '{': 'bracket_left', '}': 'bracket_right', ':': 'semicolon', '"': 'apostrophe',
           '~': 'grave_accent', '|': 'backslash', '<': 'comma', '>': 'dot', '?': 'slash', '!': '1', '@': '2', '#': '3',
           '$': '4', '%': '5', '^': '6', '&': '7', '*': '8', '(': '9', ')': '0'}
keys = []
for c in text:
    if c.islower() or c.isdigit():
        keys.append(c)
    elif c.isupper():
        keys.append('shift-' + c.lower())
    elif c in plain:
        keys.append(plain[c])
    elif c in shifted:
        keys.append('shift-' + shifted[c])
    else:
        sys.exit('unsupported character: ' + repr(c))
if '--enter' in sys.argv[3:]:
    keys.append('ret')
for k in keys:
    subprocess.run(['qm', 'sendkey', vmid, k], check=True)
print('typed', len(keys), 'keys')
