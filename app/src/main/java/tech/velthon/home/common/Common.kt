package tech.velthon.home.common

import android.app.Activity
import android.app.role.RoleManager
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Build
import android.provider.ContactsContract
import android.telecom.TelecomManager
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.core.content.ContextCompat
import tech.velthon.home.ui.V

fun Context.has(vararg perms: String) = perms.all {
    ContextCompat.checkSelfPermission(this, it) == PackageManager.PERMISSION_GRANTED
}

object Roles {
    fun isDialer(ctx: Context): Boolean =
        ctx.getSystemService(TelecomManager::class.java)?.defaultDialerPackage == ctx.packageName

    fun isSms(ctx: Context): Boolean =
        android.provider.Telephony.Sms.getDefaultSmsPackage(ctx) == ctx.packageName

    fun dialerRequest(ctx: Context): Intent =
        if (Build.VERSION.SDK_INT >= 29) ctx.getSystemService(RoleManager::class.java).createRequestRoleIntent(RoleManager.ROLE_DIALER)
        else Intent(TelecomManager.ACTION_CHANGE_DEFAULT_DIALER).putExtra(TelecomManager.EXTRA_CHANGE_DEFAULT_DIALER_PACKAGE_NAME, ctx.packageName)

    fun smsRequest(ctx: Context): Intent =
        if (Build.VERSION.SDK_INT >= 29) ctx.getSystemService(RoleManager::class.java).createRequestRoleIntent(RoleManager.ROLE_SMS)
        else Intent(android.provider.Telephony.Sms.Intents.ACTION_CHANGE_DEFAULT).putExtra(android.provider.Telephony.Sms.Intents.EXTRA_PACKAGE_NAME, ctx.packageName)
}

object People {
    /** Contact name for a phone number, or null. */
    fun nameFor(ctx: Context, number: String?): String? {
        if (number.isNullOrBlank() || !ctx.has(android.Manifest.permission.READ_CONTACTS)) return null
        return runCatching {
            val uri = Uri.withAppendedPath(ContactsContract.PhoneLookup.CONTENT_FILTER_URI, Uri.encode(number))
            ctx.contentResolver.query(uri, arrayOf(ContactsContract.PhoneLookup.DISPLAY_NAME), null, null, null)?.use {
                if (it.moveToFirst()) it.getString(0) else null
            }
        }.getOrNull()
    }

    fun initial(name: String) = name.trim().firstOrNull { it.isLetterOrDigit() }?.uppercase() ?: "#"
}

/** Asks for runtime permissions once, and offers to make VELTHON the default app for a role. */
@Composable
fun PermissionGate(perms: Array<String>, roleNeeded: Boolean, roleLabel: String, roleIntent: () -> Intent, content: @Composable () -> Unit) {
    val ctx = LocalContext.current
    var granted by remember { mutableStateOf(ctx.has(*perms)) }
    var roleOk by remember { mutableStateOf(!roleNeeded) }
    val permLauncher = rememberLauncherForActivityResult(ActivityResultContracts.RequestMultiplePermissions()) {
        granted = ctx.has(*perms)
    }
    val roleLauncher = rememberLauncherForActivityResult(ActivityResultContracts.StartActivityForResult()) {
        roleOk = it.resultCode == Activity.RESULT_OK
    }
    LaunchedEffect(Unit) { if (!granted) permLauncher.launch(perms) }

    Column(Modifier.fillMaxSize().background(V.Bg).systemBarsPadding()) {
        if (!roleOk) {
            Row(
                Modifier.padding(horizontal = 16.dp, vertical = 10.dp).fillMaxWidth()
                    .background(V.Gold.copy(alpha = .08f), RoundedCornerShape(18.dp))
                    .border(1.dp, V.Gold.copy(alpha = .33f), RoundedCornerShape(18.dp))
                    .clickable { roleLauncher.launch(roleIntent()) }
                    .padding(14.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Text("Make VELTHON your $roleLabel app", color = V.Cream, fontFamily = V.Sans, fontSize = 14.sp, modifier = Modifier.weight(1f))
                Text("Set", color = V.Gold, fontFamily = V.Sans, fontWeight = FontWeight.Medium, fontSize = 14.sp)
            }
        }
        Box(Modifier.weight(1f)) { content() }
    }
}

@Composable
fun Initial(letter: String, size: Dp = 44.dp, fontSize: Int = 17) {
    Box(
        Modifier.size(size).border(1.dp, V.Gold.copy(alpha = .35f), CircleShape),
        contentAlignment = Alignment.Center,
    ) { Text(letter, color = V.Cream, fontFamily = V.Sans, fontSize = fontSize.sp) }
}

@Composable
fun Tabs(names: List<String>, selected: Int, onSelect: (Int) -> Unit) {
    Row(
        Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()).padding(horizontal = 22.dp),
        horizontalArrangement = Arrangement.spacedBy(22.dp),
    ) {
        names.forEachIndexed { i, n ->
            val on = i == selected
            Column(Modifier.clickable { onSelect(i) }.padding(vertical = 8.dp)) {
                Text(n, color = if (on) V.Cream else V.Dim, fontFamily = V.Sans, fontSize = 15.sp, maxLines = 1, softWrap = false)
                Spacer(Modifier.height(6.dp))
                Box(Modifier.height(2.dp).width(if (on) 24.dp else 0.dp).background(V.Gold))
            }
        }
    }
}
