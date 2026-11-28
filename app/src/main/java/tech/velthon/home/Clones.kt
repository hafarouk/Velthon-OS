package tech.velthon.home

import android.app.Activity
import android.app.admin.DeviceAdminReceiver
import android.app.admin.DevicePolicyManager
import android.content.ComponentName
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.os.Build
import android.os.Bundle
import android.os.Process
import android.os.UserHandle
import android.os.UserManager
import android.widget.Toast

/**
 * App cloning through VELTHON's second space (an Android work profile owned by VELTHON).
 * A clone is a second copy of an app with its own login and data. No unlocked phone needed.
 */
object Clones {
    const val ACTION_CLONE = "tech.velthon.CLONE"
    const val ACTION_UNCLONE = "tech.velthon.UNCLONE"

    fun admin(ctx: Context) = ComponentName(ctx, ProfileAdmin::class.java)

    fun profiles(ctx: Context): List<UserHandle> =
        ctx.getSystemService(UserManager::class.java).userProfiles.filter { it != Process.myUserHandle() }

    fun ready(ctx: Context) = profiles(ctx).isNotEmpty()

    /** One-time setup of the second space; Android shows its own short setup screens. */
    fun setup(ctx: Context) {
        val i = Intent(DevicePolicyManager.ACTION_PROVISION_MANAGED_PROFILE)
            .putExtra(DevicePolicyManager.EXTRA_PROVISIONING_DEVICE_ADMIN_COMPONENT_NAME, admin(ctx))
        if (!Apps.start(ctx, i)) Toast.makeText(ctx, "This phone doesn't allow a second space", Toast.LENGTH_LONG).show()
    }

    fun clone(ctx: Context, pkg: String) {
        if (!ready(ctx)) {
            Toast.makeText(ctx, "First, set up the VELTHON second space. Then clone the app again.", Toast.LENGTH_LONG).show()
            setup(ctx); return
        }
        if (!Apps.start(ctx, Intent(ACTION_CLONE).putExtra("pkg", pkg)))
            Toast.makeText(ctx, "Couldn't reach the second space", Toast.LENGTH_SHORT).show()
    }

    fun remove(ctx: Context, pkg: String) {
        Apps.start(ctx, Intent(ACTION_UNCLONE).putExtra("pkg", pkg))
    }
}

/** Owner of the second space. Opens a door so the main VELTHON can ask it to add or remove clones. */
class ProfileAdmin : DeviceAdminReceiver() {
    override fun onProfileProvisioningComplete(ctx: Context, intent: Intent) {
        val dpm = ctx.getSystemService(DevicePolicyManager::class.java)
        val admin = Clones.admin(ctx)
        runCatching { dpm.setProfileName(admin, "VELTHON Clones") }
        runCatching {
            val f = IntentFilter().apply {
                addAction(Clones.ACTION_CLONE); addAction(Clones.ACTION_UNCLONE); addCategory(Intent.CATEGORY_DEFAULT)
            }
            dpm.addCrossProfileIntentFilter(admin, f, DevicePolicyManager.FLAG_PARENT_CAN_ACCESS_MANAGED)
        }
        runCatching { dpm.setProfileEnabled(admin) }
    }
}

/** Runs inside the second space: copies an app that is already installed into it, or hides the copy. */
class CloneActivity : Activity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val pkg = intent.getStringExtra("pkg")
        val dpm = getSystemService(DevicePolicyManager::class.java)
        val admin = Clones.admin(this)
        val msg = if (pkg == null || !dpm.isProfileOwnerApp(packageName)) "Second space isn't ready yet"
        else if (intent.action == Clones.ACTION_UNCLONE) {
            runCatching { dpm.setApplicationHidden(admin, pkg, true) }; "Clone removed"
        } else {
            runCatching { dpm.setApplicationHidden(admin, pkg, false) }
            val ok = Build.VERSION.SDK_INT >= 28 && runCatching { dpm.installExistingPackage(admin, pkg) }.getOrDefault(false)
            if (ok) "Clone ready — look for the gold 2 badge" else "This app can't be cloned"
        }
        Toast.makeText(this, msg, Toast.LENGTH_LONG).show()
        finish()
    }
}
