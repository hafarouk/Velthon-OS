package tech.velthon.home.apps

import android.annotation.SuppressLint
import android.app.DownloadManager
import android.content.Context
import android.content.Intent
import android.graphics.Bitmap
import android.net.Uri
import android.os.Bundle
import android.os.Environment
import android.webkit.*
import androidx.activity.ComponentActivity
import androidx.activity.compose.BackHandler
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.foundation.*
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.clipToBounds
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.viewinterop.AndroidView
import org.json.JSONArray
import org.json.JSONObject
import tech.velthon.home.ui.V
import tech.velthon.home.ui.VIcon
import tech.velthon.home.ui.VelthonIcon

class BrowserActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        enableEdgeToEdge(); super.onCreate(savedInstanceState)
        val start = intent?.dataString ?: intent?.getStringExtra(android.app.SearchManager.QUERY)?.let { Browse.toUrl(it) }
        setContent { BrowserScreen(start) }
    }
}

class Tab(val id: Int, val incognito: Boolean) {
    var view: WebView? = null
    val title = mutableStateOf("New tab")
    val url = mutableStateOf("")
    val progress = mutableIntStateOf(100)
}

object Browse {
    fun toUrl(q: String): String {
        val t = q.trim()
        return when {
            t.startsWith("http://") || t.startsWith("https://") -> t
            t.contains('.') && !t.contains(' ') -> "https://$t"
            else -> "https://duckduckgo.com/?q=" + Uri.encode(t)
        }
    }
    fun bookmarks(ctx: Context): List<Pair<String, String>> {
        val a = JSONArray(ctx.getSharedPreferences("vbrowser", 0).getString("bm", "[]"))
        return (0 until a.length()).map { a.getJSONObject(it).let { o -> o.getString("t") to o.getString("u") } }
    }
    fun toggleBookmark(ctx: Context, title: String, url: String) {
        val list = bookmarks(ctx).toMutableList()
        if (list.any { it.second == url }) list.removeAll { it.second == url } else list.add(0, title to url)
        ctx.getSharedPreferences("vbrowser", 0).edit().putString("bm", JSONArray(list.map { JSONObject().put("t", it.first).put("u", it.second) }).toString()).apply()
    }
}

private val QUICK = listOf("Google" to "https://www.google.com", "YouTube" to "https://m.youtube.com", "Wikipedia" to "https://en.m.wikipedia.org", "News" to "https://news.google.com", "Maps" to "https://maps.google.com", "Weather" to "https://open-meteo.com")

@SuppressLint("SetJavaScriptEnabled")
@Composable
private fun BrowserScreen(start: String?) {
    val ctx = LocalContext.current
    val focus = LocalFocusManager.current
    var nextId by remember { mutableIntStateOf(1) }
    val tabs = remember { mutableStateListOf(Tab(0, false).also { it.url.value = start ?: "" }) }
    var current by remember { mutableIntStateOf(0) }
    var showTabs by remember { mutableStateOf(false) }
    var menu by remember { mutableStateOf(false) }
    var desktop by remember { mutableStateOf(false) }
    var ver by remember { mutableIntStateOf(0) }
    val tab = tabs[current.coerceIn(0, tabs.lastIndex)]
    var address by remember(tab.id, tab.url.value) { mutableStateOf(tab.url.value) }

    fun make(c: Context, t: Tab): WebView = WebView(c).apply {
        setBackgroundColor(android.graphics.Color.BLACK)
        layoutParams = android.view.ViewGroup.LayoutParams(android.view.ViewGroup.LayoutParams.MATCH_PARENT, android.view.ViewGroup.LayoutParams.MATCH_PARENT)
        settings.javaScriptEnabled = true; settings.domStorageEnabled = true
        settings.loadWithOverviewMode = true; settings.useWideViewPort = true
        settings.builtInZoomControls = true; settings.displayZoomControls = false
        settings.setSupportMultipleWindows(false)
        if (t.incognito) { settings.cacheMode = WebSettings.LOAD_NO_CACHE; CookieManager.getInstance().setAcceptCookie(false) }
        webViewClient = object : WebViewClient() {
            override fun onPageStarted(v: WebView, url: String, favicon: Bitmap?) { t.url.value = url }
            override fun onPageFinished(v: WebView, url: String) { t.url.value = url; t.title.value = v.title ?: url }
            override fun shouldOverrideUrlLoading(v: WebView, r: WebResourceRequest): Boolean {
                val u = r.url.toString()
                if (u.startsWith("http")) return false
                runCatching { c.startActivity(Intent(Intent.ACTION_VIEW, r.url).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)) }
                return true
            }
        }
        webChromeClient = object : WebChromeClient() {
            override fun onProgressChanged(v: WebView, p: Int) { t.progress.intValue = p }
            override fun onReceivedTitle(v: WebView, title: String?) { t.title.value = title ?: "" }
        }
        setDownloadListener { url, ua, cd, mime, _ ->
            runCatching {
                val name = URLUtil.guessFileName(url, cd, mime)
                val req = DownloadManager.Request(Uri.parse(url)).setMimeType(mime).addRequestHeader("User-Agent", ua)
                    .setNotificationVisibility(DownloadManager.Request.VISIBILITY_VISIBLE_NOTIFY_COMPLETED).setDestinationInExternalPublicDir(Environment.DIRECTORY_DOWNLOADS, name)
                c.getSystemService(DownloadManager::class.java).enqueue(req)
                android.widget.Toast.makeText(c, "Downloading $name", android.widget.Toast.LENGTH_SHORT).show()
            }
        }
    }

    fun go(text: String) { focus.clearFocus(); val u = Browse.toUrl(text); val fresh = tab.view == null; tab.url.value = u; if (!fresh) tab.view?.loadUrl(u) }
    BackHandler(showTabs || menu || tab.view?.canGoBack() == true) {
        when { showTabs -> showTabs = false; menu -> menu = false; else -> tab.view?.goBack() }
    }

    Column(Modifier.fillMaxSize().background(V.Bg).systemBarsPadding().imePadding()) {
        if (showTabs) {
            Row(Modifier.fillMaxWidth().padding(16.dp), verticalAlignment = Alignment.CenterVertically) {
                Text("Tabs", color = V.Cream, fontFamily = V.Sans, fontSize = 26.sp, modifier = Modifier.weight(1f))
                Text("+ New", color = V.Gold, fontFamily = V.Sans, fontSize = 15.sp, modifier = Modifier.clickable { tabs += Tab(nextId++, false); current = tabs.lastIndex; showTabs = false }.padding(8.dp))
                Text("+ Private", color = V.Muted, fontFamily = V.Sans, fontSize = 15.sp, modifier = Modifier.clickable { tabs += Tab(nextId++, true); current = tabs.lastIndex; showTabs = false }.padding(8.dp))
            }
            LazyColumn(contentPadding = PaddingValues(horizontal = 14.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                items(tabs.toList(), key = { it.id }) { t ->
                    val i = tabs.indexOf(t)
                    Row(Modifier.fillMaxWidth().clip(RoundedCornerShape(16.dp)).background(V.Card).border(1.dp, if (i == current) V.Gold else V.CardEdge, RoundedCornerShape(16.dp))
                        .clickable { current = i; showTabs = false }.padding(14.dp), verticalAlignment = Alignment.CenterVertically) {
                        Column(Modifier.weight(1f)) {
                            Text((if (t.incognito) "🕶 " else "") + t.title.value.ifBlank { "New tab" }, color = V.Cream, fontFamily = V.Sans, fontSize = 15.sp, maxLines = 1, overflow = TextOverflow.Ellipsis)
                            Text(t.url.value.ifBlank { "VELTHON start page" }, color = V.Dim, fontFamily = V.Sans, fontSize = 12.sp, maxLines = 1, overflow = TextOverflow.Ellipsis)
                        }
                        Text("✕", color = V.Muted, fontSize = 16.sp, modifier = Modifier.clickable {
                            t.view?.destroy(); tabs.remove(t)
                            if (tabs.isEmpty()) tabs += Tab(nextId++, false)
                            current = current.coerceIn(0, tabs.lastIndex)
                        }.padding(8.dp))
                    }
                }
            }
            return@Column
        }

        // address bar
        Row(Modifier.fillMaxWidth().padding(horizontal = 10.dp, vertical = 8.dp), verticalAlignment = Alignment.CenterVertically) {
            Row(Modifier.weight(1f).clip(RoundedCornerShape(22.dp)).background(if (tab.incognito) Color(0xFF2A2440) else V.Card).border(1.dp, V.CardEdge, RoundedCornerShape(22.dp)).padding(horizontal = 14.dp, vertical = 11.dp),
                verticalAlignment = Alignment.CenterVertically) {
                Text(if (tab.url.value.startsWith("https")) "🔒 " else "", fontSize = 12.sp)
                Box(Modifier.weight(1f)) {
                    if (address.isEmpty()) Text("Search or type a web address", color = V.Dim, fontFamily = V.Sans, fontSize = 15.sp, maxLines = 1)
                    BasicTextField(address, { address = it }, singleLine = true, cursorBrush = SolidColor(V.Gold),
                        textStyle = TextStyle(color = V.Cream, fontFamily = V.Sans, fontSize = 15.sp),
                        keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Uri, imeAction = ImeAction.Go),
                        keyboardActions = KeyboardActions(onGo = { go(address) }), modifier = Modifier.fillMaxWidth())
                }
                if (tab.progress.intValue < 100) Text("✕", color = V.Muted, fontSize = 14.sp, modifier = Modifier.clickable { tab.view?.stopLoading() }.padding(start = 6.dp))
                else if (tab.url.value.isNotBlank()) Text("↻", color = V.Muted, fontSize = 16.sp, modifier = Modifier.clickable { tab.view?.reload() }.padding(start = 6.dp))
            }
            Box(Modifier.padding(start = 8.dp).size(36.dp).clip(RoundedCornerShape(10.dp)).border(1.5.dp, V.Cream, RoundedCornerShape(10.dp)).clickable { showTabs = true }, contentAlignment = Alignment.Center) {
                Text("${tabs.size}", color = V.Cream, fontFamily = V.Sans, fontSize = 14.sp)
            }
            Text("⋮", color = V.Cream, fontSize = 22.sp, modifier = Modifier.clickable { menu = !menu }.padding(horizontal = 10.dp, vertical = 4.dp))
        }
        if (tab.progress.intValue < 100) Box(Modifier.fillMaxWidth(tab.progress.intValue / 100f).height(2.dp).background(V.Gold))

        if (menu) {
            val marked = remember(ver, tab.url.value) { Browse.bookmarks(ctx).any { it.second == tab.url.value } }
            Column(Modifier.fillMaxWidth().padding(horizontal = 12.dp).clip(RoundedCornerShape(18.dp)).background(V.Card).padding(6.dp)) {
                listOf(
                    "‹  Back" to { tab.view?.goBack(); Unit }, "›  Forward" to { tab.view?.goForward(); Unit },
                    (if (marked) "★  Remove bookmark" else "☆  Bookmark") to { Browse.toggleBookmark(ctx, tab.title.value, tab.url.value); ver++ },
                    "⇪  Share page" to { ctx.startActivity(Intent.createChooser(Intent(Intent.ACTION_SEND).setType("text/plain").putExtra(Intent.EXTRA_TEXT, tab.url.value), "Share")); Unit },
                    (if (desktop) "▭  Mobile site" else "▭  Desktop site") to {
                        desktop = !desktop
                        tab.view?.settings?.userAgentString = if (desktop) "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36" else null
                        tab.view?.reload(); Unit
                    },
                    "🕶  New private tab" to { tabs += Tab(nextId++, true); current = tabs.lastIndex; Unit },
                    "⌂  Start page" to { tab.view?.loadUrl("about:blank"); tab.url.value = ""; Unit },
                ).forEach { (label, act) ->
                    Text(label, color = V.Cream, fontFamily = V.Sans, fontSize = 15.sp, modifier = Modifier.fillMaxWidth().clip(RoundedCornerShape(12.dp)).clickable { act(); menu = false }.padding(14.dp))
                }
            }
        }

        Box(Modifier.weight(1f).clipToBounds()) {
            if (tab.url.value.isNotBlank()) key(tab.id) {
                AndroidView({ c -> (tab.view ?: make(c, tab).also { tab.view = it; it.loadUrl(tab.url.value) }).also { (it.parent as? android.view.ViewGroup)?.removeView(it) } },
                    Modifier.fillMaxSize().clipToBounds())
            }
            if (tab.url.value.isBlank()) StartPage(ver) { go(it) }
        }
    }
}

@Composable
private fun StartPage(ver: Int, onOpen: (String) -> Unit) {
    val ctx = LocalContext.current
    val bm = remember(ver) { Browse.bookmarks(ctx) }
    Column(Modifier.fillMaxSize().background(V.Bg).verticalScroll(rememberScrollState()).padding(22.dp)) {
        Text("VELTHON", color = V.Gold, fontFamily = V.Sans, fontSize = 13.sp, letterSpacing = 4.sp, modifier = Modifier.padding(top = 30.dp))
        Text("Where to?", color = V.Cream, fontFamily = V.Sans, fontSize = 30.sp, modifier = Modifier.padding(top = 4.dp, bottom = 22.dp))
        QUICK.chunked(3).forEach { row ->
            Row(Modifier.fillMaxWidth().padding(bottom = 12.dp), horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                row.forEach { (n, u) ->
                    Column(Modifier.weight(1f).clip(RoundedCornerShape(18.dp)).background(V.Card).border(1.dp, V.CardEdge, RoundedCornerShape(18.dp)).clickable { onOpen(u) }.padding(vertical = 16.dp),
                        horizontalAlignment = Alignment.CenterHorizontally) {
                        Box(Modifier.size(40.dp).clip(CircleShape).background(V.Gold.copy(alpha = .15f)), contentAlignment = Alignment.Center) { Text(n.take(1), color = V.Gold, fontFamily = V.Sans, fontSize = 18.sp) }
                        Text(n, color = V.Cream, fontFamily = V.Sans, fontSize = 13.sp, modifier = Modifier.padding(top = 8.dp))
                    }
                }
            }
        }
        if (bm.isNotEmpty()) {
            Text("BOOKMARKS", color = V.Gold, fontFamily = V.Sans, fontSize = 11.sp, letterSpacing = 1.5.sp, modifier = Modifier.padding(top = 18.dp, bottom = 8.dp))
            bm.forEach { (t, u) ->
                Row(Modifier.fillMaxWidth().clickable { onOpen(u) }.padding(vertical = 12.dp), verticalAlignment = Alignment.CenterVertically) {
                    VelthonIcon(VIcon.Browser, 20.dp, line = V.Cream, accent = V.Gold)
                    Column(Modifier.padding(start = 12.dp)) {
                        Text(t, color = V.Cream, fontFamily = V.Sans, fontSize = 15.sp, maxLines = 1, overflow = TextOverflow.Ellipsis)
                        Text(u, color = V.Dim, fontFamily = V.Sans, fontSize = 12.sp, maxLines = 1, overflow = TextOverflow.Ellipsis)
                    }
                }
            }
        }
    }
}
