#!/bin/bash
# Installs VELTHON on the emulator, opens every screen, takes a screenshot of each,
# and records any crash. Results go to shots/ (report.txt + PNGs).
set -u
P=tech.velthon.home
mkdir -p shots
R=shots/report.txt
: > $R

adb install -r -g VELTHON-Home.apk >> $R 2>&1 || { echo "INSTALL FAILED" >> $R; exit 1; }
# permissions a person would grant on the phone
for perm in CAMERA RECORD_AUDIO READ_CONTACTS WRITE_CONTACTS READ_CALL_LOG CALL_PHONE READ_SMS SEND_SMS RECEIVE_SMS READ_CALENDAR WRITE_CALENDAR \
  READ_MEDIA_IMAGES READ_MEDIA_VIDEO READ_MEDIA_AUDIO POST_NOTIFICATIONS READ_PHONE_STATE; do adb shell pm grant $P android.permission.$perm 2>/dev/null; done
adb shell appops set $P SYSTEM_ALERT_WINDOW allow
adb shell appops set $P GET_USAGE_STATS allow
adb shell appops set $P MANAGE_EXTERNAL_STORAGE allow
adb shell appops set $P WRITE_SETTINGS allow
adb shell cmd role add-role-holder android.app.role.HOME $P 2>/dev/null
adb shell cmd notification allow_listener $P/$P.NotifService 2>/dev/null
# turn on the VELTHON keyboard
adb shell ime enable $P/.ime.VKeyboard >> $R 2>&1
adb shell ime set $P/.ime.VKeyboard >> $R 2>&1
# turn on the VELTHON shade (accessibility) so the top bar, gestures, edge panel and app lock run
adb shell settings put secure enabled_accessibility_services $P/$P.shade.ShadeService
adb shell settings put secure accessibility_enabled 1
# put a photo and a song on the phone so Gallery and Music have something to show
python3 - <<'EOF'
import struct, zlib, math, wave
w,h=320,240
raw=b''.join(b'\x00'+b''.join(bytes([int(30+200*x/w),int(30+160*y/h),60]) for x in range(w)) for y in range(h))
def chunk(t,d): return struct.pack('>I',len(d))+t+d+struct.pack('>I',zlib.crc32(t+d)&0xffffffff)
open('test_photo.png','wb').write(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',w,h,8,2,0,0,0))+chunk(b'IDAT',zlib.compress(raw))+chunk(b'IEND',b''))
sr=22050
with wave.open('test_song.wav','wb') as f:
    f.setnchannels(1); f.setsampwidth(2); f.setframerate(sr)
    f.writeframes(b''.join(struct.pack('<h',int(8000*math.sin(2*math.pi*440*i/sr))) for i in range(sr*30)))
EOF
adb push test_photo.png /sdcard/DCIM/test_photo.png > /dev/null
adb push test_song.wav /sdcard/Music/test_song.wav > /dev/null
adb shell am broadcast -a android.intent.action.MEDIA_SCANNER_SCAN_FILE -d file:///sdcard/DCIM/test_photo.png > /dev/null
adb shell am broadcast -a android.intent.action.MEDIA_SCANNER_SCAN_FILE -d file:///sdcard/Music/test_song.wav > /dev/null
adb shell content call --uri content://media/external/file --method scan_volume --arg external_primary > /dev/null 2>&1
sleep 3

adb logcat -c
crashes=0
shot() { # name, activity, extra args...
  local name=$1; shift; local act=$1; shift
  adb shell am force-stop $P
  adb logcat -c
  adb shell am start -W -n $P/$act "$@" > /dev/null 2>&1
  sleep ${WAIT:-5}
  adb exec-out screencap -p > shots/$name.png
  if adb logcat -d | grep -q "FATAL EXCEPTION"; then
    crashes=$((crashes+1)); echo "CRASH  $name" >> $R
    adb logcat -d | grep -A 25 "FATAL EXCEPTION" >> $R
  elif ! adb shell dumpsys activity activities | grep -qE "(topResumedActivity|mResumedActivity|ResumedActivity).*$P"; then
    echo "CLOSED $name (no crash logged, screen not in front)" >> $R
  else
    echo "OK     $name" >> $R
  fi
}

WAIT=11 shot 01_boot_intro .MainActivity
WAIT=6 shot 02_home .MainActivity
shot 03_setup .SetupActivity
shot 04_settings .tools.SettingsActivity
shot 05_phone .phone.PhoneActivity
shot 06_contacts .phone.ContactsActivity
shot 07_messages .sms.MessagesActivity
shot 08_clock .clock.ClockActivity
shot 09_alarm_ringing .clock.RingActivity --ei id 999001 --es label "Test alarm"
shot 10_camera .media.CameraActivity
shot 11_gallery .media.GalleryActivity
shot 12_music .media.MusicActivity
shot 13_recorder .media.RecorderActivity
WAIT=8 shot 14_weather .apps.WeatherActivity
shot 15_browser .apps.BrowserActivity
shot 16_calendar .apps.CalendarActivity
shot 17_files .apps.FilesActivity
shot 18_calculator .tools.CalculatorActivity
shot 19_notes .tools.NotesActivity
shot 20_recents .system.RecentsActivity
shot 21_app_lock .system.AppLockActivity

# a real web page in the VELTHON browser
WAIT=10 shot 15b_browser_page .apps.BrowserActivity -d https://example.com
# keyboard: force-stop above resets the keyboard choice, so choose VELTHON keyboard again
adb shell am force-stop $P
adb shell ime enable $P/.ime.VKeyboard > /dev/null; adb shell ime set $P/.ime.VKeyboard >> $R 2>&1
 adb shell am start -n $P/.apps.BrowserActivity > /dev/null; sleep 4
read W H < <(adb shell wm size | sed 's/.*: //; s/x/ /')
adb shell input tap $((W/2)) $((H*7/100)); sleep 4
adb exec-out screencap -p > shots/22_keyboard.png
adb logcat -d | grep -q "FATAL EXCEPTION" && { crashes=$((crashes+1)); echo "CRASH  22_keyboard" >> $R; adb logcat -d | grep -A 25 "FATAL EXCEPTION" >> $R; } || echo "OK     22_keyboard" >> $R

# home again, then pull down the VELTHON shade by tapping the top bar
adb shell input keyevent KEYCODE_HOME; sleep 3
adb shell input swipe $((W/2)) 5 $((W/2)) $((H/2)) 300; sleep 3
adb exec-out screencap -p > shots/23_shade.png
adb shell input keyevent KEYCODE_BACK; sleep 1
# volume panel
adb shell input keyevent KEYCODE_VOLUME_UP; sleep 1
adb exec-out screencap -p > shots/24_volume.png

echo "" >> $R
echo "Crashes: $crashes" >> $R
adb logcat -d -b crash >> shots/crash_buffer.txt 2>&1
cat $R
exit 0
