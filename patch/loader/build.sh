#!/bin/sh
# 编译外挂：32 位给《阿卡姆疯人院》《阿卡姆之城》《阿卡姆起源》，64 位给《阿卡姆骑士》（装的时候改名成 dinput8.dll）。要 zig 0.13
set -e; cd "$(dirname "$0")"; Z=${ZIG:-zig}
$Z cc -target x86-windows-gnu -shared -O2 -s -fno-builtin -nodefaultlibs -Wl,--entry=DllMain -o dinput8.dll dinput8.c dinput8.def -lkernel32 -luser32
$Z cc -target x86_64-windows-gnu -shared -O2 -s -fno-builtin -o dinput8_64.dll dinput8.c dinput8_64.def -lkernel32 -luser32
rm -f *.lib *.pdb
