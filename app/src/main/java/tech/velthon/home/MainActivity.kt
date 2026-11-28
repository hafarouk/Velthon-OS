package tech.velthon.home

import tech.velthon.home.ui.V
import android.content.Intent
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.OnBackPressedCallback
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.animation.AnimatedContent
import androidx.compose.animation.core.tween
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.togetherWith
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.mutableStateOf
import androidx.core.view.WindowCompat
import androidx.core.view.WindowInsetsCompat
import androidx.core.view.WindowInsetsControllerCompat
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.lifecycle.lifecycleScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import tech.velthon.home.ui.BootIntro
import tech.velthon.home.ui.HomeRoot
import tech.velthon.home.ui.LockScreen
import tech.velthon.home.ui.Space
import java.util.Calendar

enum class Stage { Intro, Lock, Home }

class MainActivity : ComponentActivity() {
    private val stage = mutableStateOf(Stage.Home)
    private val apps = mutableStateOf<List<AppEntry>>(emptyList())
    private val drawer = mutableStateOf(false)
    private val panel = mutableStateOf(false)

    override fun onCreate(savedInstanceState: Bundle?) {
        enableEdgeToEdge()
        super.onCreate(savedInstanceState)
        if (Phone.isFreshBoot(this)) stage.value = Stage.Intro
        LockGuard.start(this)

        onBackPressedDispatcher.addCallback(this, object : OnBackPressedCallback(true) {
            override fun handleOnBackPressed() {
                when {
                    drawer.value -> drawer.value = false
                    panel.value -> panel.value = false
                }
            }
        })

        setContent {
            LaunchedEffect(stage.value) {
                // First time on Home: open the setup checklist once.
                val prefs = getSharedPreferences("velthon", MODE_PRIVATE)
                if (stage.value == Stage.Home && !prefs.getBoolean("setupShown", false) && Setup.remaining(this@MainActivity) > 0) {
                    prefs.edit().putBoolean("setupShown", true).apply()
                    startActivity(Intent(this@MainActivity, SetupActivity::class.java))
                }
                val c = WindowCompat.getInsetsController(window, window.decorView)
                c.systemBarsBehavior = WindowInsetsControllerCompat.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE
                c.isAppearanceLightNavigationBars = tech.velthon.home.ui.V.theme.light
                c.hide(WindowInsetsCompat.Type.statusBars())          // VELTHON draws its own status bar
                if (stage.value == Stage.Home) c.show(WindowInsetsCompat.Type.navigationBars())
                else c.hide(WindowInsetsCompat.Type.navigationBars())
            }
            Box(Modifier.fillMaxSize().background(V.Bg)) {
                AnimatedContent(
                    stage.value,
                    transitionSpec = { fadeIn(tween(450)) togetherWith fadeOut(tween(450)) },
                    label = "stage",
                ) { s ->
                    when (s) {
                        Stage.Intro -> BootIntro {
                            Phone.markIntroPlayed(this@MainActivity)
                            stage.value = Stage.Lock
                        }
                        Stage.Lock -> LockScreen(Space.forHour(Calendar.getInstance().get(Calendar.HOUR_OF_DAY))) {
                            stage.value = Stage.Home
                        }
                        Stage.Home -> HomeRoot(
                            apps = apps.value,
                            drawerOpen = drawer.value,
                            panelOpen = panel.value,
                            setDrawer = { drawer.value = it },
                            setPanel = { panel.value = it },
                            onReplayIntro = { stage.value = Stage.Intro },
                        )
                    }
                }
            }
        }
    }

    override fun onResume() {
        super.onResume()
        lifecycleScope.launch {
            apps.value = withContext(Dispatchers.Default) { Apps.load(this@MainActivity) }
        }
    }

    /** Pressing Home while on the home screen closes the drawer / panel. */
    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        drawer.value = false
        panel.value = false
    }
}
