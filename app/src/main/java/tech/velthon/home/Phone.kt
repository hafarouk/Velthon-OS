package tech.velthon.home

import android.annotation.SuppressLint
import android.app.AlarmManager
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.hardware.camera2.CameraCharacteristics
import android.hardware.camera2.CameraManager
import android.os.BatteryManager
import android.provider.Settings
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

data class BatteryState(val percent: Int, val charging: Boolean)

object Phone {
    fun battery(ctx: Context): BatteryState {
        val i = ctx.registerReceiver(null, IntentFilter(Intent.ACTION_BATTERY_CHANGED))
        val level = i?.getIntExtra(BatteryManager.EXTRA_LEVEL, -1) ?: -1
        val scale = i?.getIntExtra(BatteryManager.EXTRA_SCALE, 100) ?: 100
        val status = i?.getIntExtra(BatteryManager.EXTRA_STATUS, -1) ?: -1
        val pct = if (level >= 0 && scale > 0) level * 100 / scale else 0
        return BatteryState(pct, status == BatteryManager.BATTERY_STATUS_CHARGING || status == BatteryManager.BATTERY_STATUS_FULL)
    }

    fun nextAlarm(ctx: Context): String? {
        val am = ctx.getSystemService(AlarmManager::class.java) ?: return null
        val next = am.nextAlarmClock ?: return null
        return SimpleDateFormat("EEE h:mm a", Locale.getDefault()).format(Date(next.triggerTime))
    }

    // ---- Flashlight (a real toggle, no permission needed) ----
    private var torchOn = false
    fun torchState() = torchOn
    fun toggleTorch(ctx: Context): Boolean {
        val cm = ctx.getSystemService(CameraManager::class.java) ?: return false
        val id = cm.cameraIdList.firstOrNull {
            cm.getCameraCharacteristics(it).get(CameraCharacteristics.FLASH_INFO_AVAILABLE) == true
        } ?: return false
        return runCatching { cm.setTorchMode(id, !torchOn); torchOn = !torchOn; torchOn }.getOrDefault(false)
    }

    /** Pull down the system notification shade (works on most phones, incl. HyperOS). */
    @SuppressLint("WrongConstant")
    fun openNotifications(ctx: Context) {
        runCatching {
            val sb = ctx.getSystemService("statusbar")
            Class.forName("android.app.StatusBarManager").getMethod("expandNotificationsPanel").invoke(sb)
        }
    }

    // ---- Play the intro once after every restart ----
    private fun bootCount(ctx: Context): Int =
        runCatching { Settings.Global.getInt(ctx.contentResolver, Settings.Global.BOOT_COUNT) }.getOrDefault(-1)

    fun isFreshBoot(ctx: Context): Boolean {
        val prefs = ctx.getSharedPreferences("velthon", Context.MODE_PRIVATE)
        val now = bootCount(ctx)
        val last = prefs.getInt("introBoot", Int.MIN_VALUE)
        return now == -1 && last == Int.MIN_VALUE || now != last
    }

    fun markIntroPlayed(ctx: Context) {
        ctx.getSharedPreferences("velthon", Context.MODE_PRIVATE).edit()
            .putInt("introBoot", bootCount(ctx)).apply()
    }
}
