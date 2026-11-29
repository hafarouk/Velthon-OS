package tech.velthon.home

import android.app.role.RoleManager
import android.content.Context
import android.content.Intent
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.provider.Settings
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.itemsIndexed
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import tech.velthon.home.common.Roles
import tech.velthon.home.shade.Shade
import tech.velthon.home.ui.V

/** One step of the VELTHON setup, with a live check. */
class Step(val title: String, val how: String, val done: (Context) -> Boolean, val open: (Context) -> Unit)

object Setup {
    fun isHome(ctx: Context): Boolean =
        if (Build.VERSION.SDK_INT >= 29) ctx.getSystemService(RoleManager::class.java).isRoleHeld(RoleManager.ROLE_HOME)
        else ctx.packageManager.resolveActivity(Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_HOME), 0)?.activityInfo?.packageName == ctx.packageName

    fun askHome(ctx: Context) {
        val i = if (Build.VERSION.SDK_INT >= 29) ctx.getSystemService(RoleManager::class.java).createRequestRoleIntent(RoleManager.ROLE_HOME)
        else Intent(Settings.ACTION_HOME_SETTINGS)
        if (!Apps.start(ctx, i)) Apps.start(ctx, Intent(Settings.ACTION_HOME_SETTINGS))
    }

    private fun appInfo(ctx: Context) = Apps.start(ctx, Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.parse("package:" + ctx.packageName)))
    private fun p(ctx: Context) = ctx.getSharedPreferences("velthon", Context.MODE_PRIVATE)

    val steps = listOf(
        Step("Make VELTHON your home screen", "So the Home button always comes back to VELTHON.", { isHome(it) }, { askHome(it) }),
        Step("Allow restricted settings", "App info → ⋮ (top right) → Allow restricted settings. Come back here after.",
            { Shade.running() || Notifs.allowed(it) || p(it).getBoolean("restrictedDone", false) },
            { p(it).edit().putBoolean("restrictedDone", true).apply(); appInfo(it) }),
        Step("Turn on VELTHON shade", "Downloaded apps → VELTHON shade → On. Gives the top bar, pull-down shade, gestures and volume.", { Shade.running() }, { Shade.openAccessibility(it) }),
        Step("Show notifications in VELTHON", "Turn on “VELTHON notifications”.", { Notifs.allowed(it) }, { Notifs.askAccess(it) }),
        Step("VELTHON lock screen", "Allow “Display over other apps”.", { LockGuard.canShow(it) }, { LockGuard.askShow(it) }),
        Step("Brightness and rotation", "Allow “Modify system settings”.", { Shade.canWrite(it) }, { Shade.askWrite(it) }),
        Step("Turn on VELTHON keyboard", "Switch on “VELTHON keyboard”, then come back.", { tech.velthon.home.ime.Keys.enabled(it) }, { tech.velthon.home.ime.Keys.openEnable(it) }),
        Step("Use VELTHON keyboard", "Choose “VELTHON keyboard” in the list.", { tech.velthon.home.ime.Keys.chosen(it) }, { tech.velthon.home.ime.Keys.pick(it) }),
        Step("Recent apps & screen time", "Find VELTHON and switch on usage access.", { tech.velthon.home.system.Usage.allowed(it) }, { tech.velthon.home.system.Usage.ask(it) }),
        Step("Make VELTHON your phone app", "Calls open in VELTHON Phone, with call recording.", { Roles.isDialer(it) }, { Apps.start(it, Roles.dialerRequest(it)) }),
        Step("Make VELTHON your messages app", "Texts open in VELTHON Messages.", { Roles.isSms(it) }, { Apps.start(it, Roles.smsRequest(it)) }),
        Step("Keep VELTHON running (Xiaomi)", "Other permissions: Autostart, Show on lock screen, Pop-up windows in background. Battery saver: No restrictions.",
            { p(it).getBoolean("xiaomiDone", false) }, { p(it).edit().putBoolean("xiaomiDone", true).apply(); appInfo(it) }),
    )

    fun remaining(ctx: Context) = steps.count { !it.done(ctx) }
}

class SetupActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) { enableEdgeToEdge(); super.onCreate(savedInstanceState) }
    override fun onResume() {
        super.onResume()
        setContent { SetupScreen { finish() } }
    }
}

@Composable
private fun SetupScreen(onDone: () -> Unit) {
    val ctx = androidx.compose.ui.platform.LocalContext.current
    val left = Setup.remaining(ctx)
    LazyColumn(Modifier.fillMaxSize().background(V.Bg).systemBarsPadding(), contentPadding = PaddingValues(18.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
        item {
            Text("Set up VELTHON", color = V.Cream, fontFamily = V.Sans, fontSize = 30.sp, modifier = Modifier.padding(top = 10.dp))
            Text(if (left == 0) "All done. Enjoy VELTHON." else "$left steps left · about 2 minutes · tap each one",
                color = V.Gold, fontFamily = V.Sans, fontSize = 13.sp, modifier = Modifier.padding(top = 6.dp, bottom = 8.dp))
        }
        itemsIndexed(Setup.steps) { i, s ->
            val ok = s.done(ctx)
            Row(
                Modifier.fillMaxWidth().background(V.Card, RoundedCornerShape(20.dp)).border(1.dp, if (ok) V.CardEdge else V.GoldEdge, RoundedCornerShape(20.dp))
                    .clickable { s.open(ctx) }.padding(16.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Box(
                    Modifier.size(34.dp).clip(CircleShape).background(if (ok) V.Gold else V.Surface).border(1.dp, V.GoldEdge, CircleShape),
                    contentAlignment = Alignment.Center,
                ) { Text(if (ok) "✓" else "${i + 1}", color = if (ok) V.Ink else V.Cream, fontFamily = V.Sans, fontSize = 15.sp) }
                Column(Modifier.weight(1f).padding(start = 14.dp)) {
                    Text(s.title, color = if (ok) V.Muted else V.Cream, fontFamily = V.Sans, fontWeight = FontWeight.Medium, fontSize = 15.sp)
                    if (!ok) Text(s.how, color = V.Muted, fontFamily = V.Sans, fontSize = 12.sp, modifier = Modifier.padding(top = 3.dp))
                }
            }
        }
        item {
            Text(if (left == 0) "Done" else "Later", color = V.Ink, fontFamily = V.Sans, fontWeight = FontWeight.Medium, fontSize = 16.sp,
                modifier = Modifier.padding(top = 8.dp).fillMaxWidth().clip(RoundedCornerShape(18.dp)).background(V.Gold).clickable(onClick = onDone).padding(16.dp),
            )
        }
    }
}
