package tech.velthon.home.ime

import android.content.ClipboardManager
import android.content.Context
import android.inputmethodservice.InputMethodService
import android.view.HapticFeedbackConstants
import android.view.KeyEvent
import android.view.View
import android.view.inputmethod.EditorInfo
import android.view.inputmethod.InputMethodManager
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.gestures.awaitEachGesture
import androidx.compose.foundation.gestures.awaitFirstDown
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.input.pointer.positionChange
import androidx.compose.ui.platform.ComposeView
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.zIndex
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import tech.velthon.home.shade.OverlayOwner
import tech.velthon.home.ui.V
import tech.velthon.home.ui.VIcon
import tech.velthon.home.ui.VelthonIcon

/** The VELTHON keyboard: its own design, English and Arabic, symbols, emoji, suggestions and clipboard. */
class VKeyboard : InputMethodService() {
    private val owner = OverlayOwner()
    val enterLabel = mutableStateOf("↵")
    val shiftAuto = mutableStateOf(true)
    val suggestions = mutableStateOf(listOf<String>())
    private var word = StringBuilder()

    override fun onCreate() { super.onCreate(); owner.start(); Words.load(this) }
    override fun onDestroy() { owner.stop(); super.onDestroy() }

    override fun onCreateInputView(): View {
        window.window?.decorView?.let { owner.attach(it) }
        return ComposeView(this).also { owner.attach(it); it.setContent { KeyboardUi(this) } }
    }

    override fun onStartInputView(info: EditorInfo, restarting: Boolean) {
        super.onStartInputView(info, restarting)
        enterLabel.value = when (info.imeOptions and EditorInfo.IME_MASK_ACTION) {
            EditorInfo.IME_ACTION_GO -> "Go"; EditorInfo.IME_ACTION_SEARCH -> "Search"
            EditorInfo.IME_ACTION_SEND -> "Send"; EditorInfo.IME_ACTION_NEXT -> "Next"
            EditorInfo.IME_ACTION_DONE -> "Done"; else -> "↵"
        }
        word.clear(); suggestions.value = emptyList(); checkAutoShift()
    }

    fun tap(v: View) { v.performHapticFeedback(HapticFeedbackConstants.KEYBOARD_TAP) }

    fun type(s: String) {
        val ic = currentInputConnection ?: return
        if (s == " ") {
            // double space → ". "
            val before = ic.getTextBeforeCursor(2, 0)?.toString() ?: ""
            if (before.length == 2 && before[1] == ' ' && before[0].isLetterOrDigit()) { ic.deleteSurroundingText(1, 0); ic.commitText(". ", 1) }
            else ic.commitText(" ", 1)
            Words.learn(this, word.toString()); word.clear()
        } else {
            ic.commitText(s, 1)
            if (s.all { it.isLetter() || it == '\'' }) word.append(s) else { Words.learn(this, word.toString()); word.clear() }
        }
        refresh()
    }

    fun pick(s: String) {
        val ic = currentInputConnection ?: return
        ic.deleteSurroundingText(word.length, 0)
        ic.commitText("$s ", 1)
        Words.learn(this, s); word.clear(); refresh()
    }

    fun backspace() {
        val ic = currentInputConnection ?: return
        val sel = ic.getSelectedText(0)
        if (!sel.isNullOrEmpty()) ic.commitText("", 1) else ic.deleteSurroundingText(1, 0)
        if (word.isNotEmpty()) word.setLength(word.length - 1)
        refresh()
    }

    fun enter() {
        val ic = currentInputConnection ?: return
        val action = currentInputEditorInfo.imeOptions and EditorInfo.IME_MASK_ACTION
        Words.learn(this, word.toString()); word.clear()
        if (enterLabel.value != "↵" && (currentInputEditorInfo.imeOptions and EditorInfo.IME_FLAG_NO_ENTER_ACTION) == 0) ic.performEditorAction(action)
        else ic.sendKeyEvent(KeyEvent(KeyEvent.ACTION_DOWN, KeyEvent.KEYCODE_ENTER)).also { ic.sendKeyEvent(KeyEvent(KeyEvent.ACTION_UP, KeyEvent.KEYCODE_ENTER)) }
        refresh()
    }

    fun moveCursor(by: Int) {
        val code = if (by > 0) KeyEvent.KEYCODE_DPAD_RIGHT else KeyEvent.KEYCODE_DPAD_LEFT
        repeat(kotlin.math.abs(by)) { sendDownUpKeyEvents(code) }
        word.clear(); suggestions.value = emptyList()
    }

    fun paste(text: String) { currentInputConnection?.commitText(text, 1); word.clear(); refresh() }
    fun clip(): String? = runCatching { getSystemService(ClipboardManager::class.java).primaryClip?.getItemAt(0)?.coerceToText(this)?.toString() }.getOrNull()
    fun nextKeyboard() { getSystemService(InputMethodManager::class.java).showInputMethodPicker() }

    private fun refresh() { suggestions.value = Words.suggest(word.toString()); checkAutoShift() }
    private fun checkAutoShift() {
        val before = currentInputConnection?.getTextBeforeCursor(3, 0)?.toString() ?: ""
        shiftAuto.value = before.isEmpty() || before.trimEnd().let { it.isEmpty() || it.last() in ".!?\n" } && (before.isEmpty() || before.last().isWhitespace())
    }
}

/** A small word list plus the words you use most, so suggestions learn you. Stays on the phone. */
object Words {
    private val base = ("the and you that was for are with his they this have from one had word but not what all were when your can said there use each which she how their will other about out many then them these some her would make like him into time has look two more write see number way could people than first water been call who its now find long down day did get come made may part over new sound take only little work know place year live back give most very after thing our just name good sentence man think say great where help through much before line right too mean old any same tell boy follow came want show also around form three small set put end does another well large must big even such because turn here why ask went men read need land different home us move try kind hand picture again change off play spell air away animal house point page letter mother answer found study still learn should world high every near add food between own below country plant last school father keep tree never start city earth eye light thought head under story saw left don't few while along might close something seem next hard open example begin life always those both paper together got group often run important until children side feet car mile night walk white sea began grow took river four carry state once book hear stop without second later miss idea enough eat face watch far really almost let above girl sometimes mountain cut young talk soon list song being leave family it's hello thanks thank please okay ok yes no sorry love today tomorrow tonight morning meeting call later where's what's i'm i'll can't won't didn't doesn't isn't let's great awesome sure maybe sounds perfect").split(" ")
    private val learned = mutableMapOf<String, Int>()
    private var loaded = false

    fun load(ctx: Context) {
        if (loaded) return; loaded = true
        ctx.getSharedPreferences("vkeys", Context.MODE_PRIVATE).all.forEach { (k, v) -> (v as? Int)?.let { learned[k] = it } }
    }
    fun learn(ctx: Context, w: String) {
        val k = w.lowercase(); if (k.length < 2) return
        val n = (learned[k] ?: 0) + 1; learned[k] = n
        ctx.getSharedPreferences("vkeys", Context.MODE_PRIVATE).edit().putInt(k, n).apply()
    }
    fun suggest(prefix: String): List<String> {
        if (prefix.isEmpty()) return emptyList()
        val p = prefix.lowercase()
        val pool = (learned.keys.sortedByDescending { learned[it] } + base).distinct().filter { it.startsWith(p) && it != p }.take(3)
        val cased = { w: String -> if (prefix.first().isUpperCase()) w.replaceFirstChar { it.uppercase() } else w }
        return (listOf(prefix) + pool.map(cased)).distinct().take(3)
    }
}

private enum class Page { Letters, Symbols, More, Emoji }

private val EN = listOf("qwertyuiop", "asdfghjkl", "zxcvbnm")
private val AR = listOf(listOf("ض","ص","ث","ق","ف","غ","ع","ه","خ","ح","ج"), listOf("ش","س","ي","ب","ل","ا","ت","ن","م","ك","ط"), listOf("ئ","ء","ؤ","ر","لا","ى","ة","و","ز","ظ","د"))
private val SYM = listOf("1234567890".map { it.toString() }, listOf("@","#","$","_","&","-","+","(",")","/"), listOf("*","\"","'",":",";","!","?"))
private val MORE = listOf(listOf("~","`","|","•","√","π","÷","×","¶","∆"), listOf("£","€","¥","^","°","=","{","}","\\","%"), listOf("©","®","™","✓","[","]","<",">"))
private val EMOJI = listOf("😀","😂","🥰","😍","😎","🤔","😅","😢","😡","👍","👏","🙏","💪","🎉","❤️","🔥","✨","⭐","🌙","☀️","🌧️","☕","🍕","🎂","🚗","✈️","🏠","📱","💼","📌","✅","❌","👋","🤝","👀","💯")

@Composable
private fun KeyboardUi(ime: VKeyboard) {
    val ctx = ime
    val prefs = remember { ctx.getSharedPreferences("vkeys_ui", Context.MODE_PRIVATE) }
    var page by remember { mutableStateOf(Page.Letters) }
    var arabic by remember { mutableStateOf(prefs.getBoolean("arabic", false)) }
    var shift by remember { mutableStateOf(false) }
    var caps by remember { mutableStateOf(false) }
    var lastShift by remember { mutableLongStateOf(0L) }
    val auto by ime.shiftAuto
    val upper = caps || shift || (auto && !arabic)
    val sug by ime.suggestions
    val enter by ime.enterLabel
    val view = androidx.compose.ui.platform.LocalView.current
    val clip = remember(sug) { ime.clip()?.takeIf { it.isNotBlank() } }

    fun type(s: String) {
        ime.tap(view); ime.type(if (upper && page == Page.Letters) s.uppercase() else s)
        if (shift && !caps) shift = false
    }

    Column(
        Modifier.fillMaxWidth().background(V.Bg).navigationBarsPadding().padding(horizontal = 4.dp).padding(bottom = 6.dp),
    ) {
        // top strip: suggestions, or clipboard and tools
        Row(Modifier.fillMaxWidth().height(44.dp), verticalAlignment = Alignment.CenterVertically) {
            if (sug.isNotEmpty()) {
                sug.forEachIndexed { i, w ->
                    Box(Modifier.weight(1f).fillMaxHeight().clickable { ime.tap(view); ime.pick(w) }, contentAlignment = Alignment.Center) {
                        Text(w, color = if (i == 1 || sug.size == 1) V.Gold else V.Cream, fontFamily = V.Sans, fontSize = 16.sp, fontWeight = if (i == 1) FontWeight.Medium else FontWeight.Normal, maxLines = 1)
                    }
                    if (i < sug.lastIndex) Box(Modifier.width(1.dp).height(20.dp).background(V.CardEdge))
                }
            } else {
                Text("VELTHON", color = V.Gold, fontFamily = V.Sans, fontSize = 12.sp, letterSpacing = 2.sp, modifier = Modifier.padding(horizontal = 10.dp))
                Row(Modifier.weight(1f).horizontalScroll(rememberScrollState()), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    if (clip != null) Chip("📋 " + clip.take(22).replace('\n', ' ') + if (clip.length > 22) "…" else "") { ime.tap(view); ime.paste(clip) }
                    Chip(if (arabic) "English" else "العربية") { arabic = !arabic; prefs.edit().putBoolean("arabic", arabic).apply(); page = Page.Letters }
                    Chip(if (page == Page.Emoji) "ABC" else "😀 Emoji") { page = if (page == Page.Emoji) Page.Letters else Page.Emoji }
                }
                Box(Modifier.size(44.dp).clickable { ime.requestHideSelf(0) }, contentAlignment = Alignment.Center) { Text("⌄", color = V.Muted, fontSize = 20.sp) }
            }
        }

        val rowH = 50.dp
        when (page) {
            Page.Emoji -> {
                EMOJI.chunked(9).forEach { r ->
                    Row(Modifier.fillMaxWidth().height(rowH)) { r.forEach { e -> Key(e, Modifier.weight(1f), plain = true, size = 22) { ime.tap(view); ime.type(e) } } }
                }
            }
            else -> {
                val rows: List<List<String>> = when (page) {
                    Page.Symbols -> SYM; Page.More -> MORE
                    else -> if (arabic) AR else EN.map { r -> r.map { it.toString() } }
                }
                if (page == Page.Letters) Row(Modifier.fillMaxWidth().height(42.dp)) {
                    "1234567890".forEach { d -> Key(d.toString(), Modifier.weight(1f), plain = true, size = 16) { type(d.toString()) } }
                }
                rows.forEachIndexed { i, r ->
                    Row(Modifier.fillMaxWidth().height(rowH), horizontalArrangement = Arrangement.Center) {
                        if (i == 1 && !arabic && page == Page.Letters) Spacer(Modifier.weight(0.5f))
                        if (i == rows.lastIndex) {
                            if (page == Page.Letters && !arabic) Key(if (caps) "⇪" else "⇧", Modifier.weight(1.5f), special = true, on = shift || caps || auto) {
                                ime.tap(view)
                                val now = System.currentTimeMillis()
                                if (now - lastShift < 300) { caps = true; shift = false } else if (caps) { caps = false; shift = false } else shift = !shift
                                lastShift = now
                            } else if (page != Page.Letters) Key(if (page == Page.Symbols) "=\\<" else "?123", Modifier.weight(1.5f), special = true, size = 14) {
                                page = if (page == Page.Symbols) Page.More else Page.Symbols
                            }
                        }
                        r.forEach { k -> Key(if (upper && page == Page.Letters) k.uppercase() else k, Modifier.weight(1f)) { type(k) } }
                        if (i == 1 && !arabic && page == Page.Letters) Spacer(Modifier.weight(0.5f))
                        if (i == rows.lastIndex) BackKey(Modifier.weight(1.5f), ime)
                    }
                }
            }
        }
        // bottom row
        Row(Modifier.fillMaxWidth().height(rowH)) {
            Key(if (page == Page.Letters) "?123" else "ABC", Modifier.weight(1.5f), special = true, size = 14) { ime.tap(view); page = if (page == Page.Letters) Page.Symbols else Page.Letters }
            Key(if (arabic) "،" else ",", Modifier.weight(1f), special = true) { type(if (arabic) "،" else ",") }
            SpaceKey(Modifier.weight(4.5f), if (arabic) "عربي" else "VELTHON", ime)
            Key(".", Modifier.weight(1f), special = true) { type(".") }
            Key(enter, Modifier.weight(1.6f), gold = true, size = if (enter.length > 1) 14 else 20) { ime.tap(view); ime.enter() }
        }
    }
}

@Composable
private fun Chip(text: String, onClick: () -> Unit) {
    Text(
        text, color = V.Cream, fontFamily = V.Sans, fontSize = 13.sp, maxLines = 1,
        modifier = Modifier.clip(RoundedCornerShape(14.dp)).background(V.Card).border(1.dp, V.CardEdge, RoundedCornerShape(14.dp)).clickable(onClick = onClick).padding(horizontal = 12.dp, vertical = 6.dp),
    )
}

@Composable
private fun Key(
    label: String, modifier: Modifier, special: Boolean = false, gold: Boolean = false, on: Boolean = false,
    plain: Boolean = false, size: Int = 20, onClick: () -> Unit,
) {
    var down by remember { mutableStateOf(false) }
    val shape = RoundedCornerShape(10.dp)
    Box(modifier.fillMaxHeight().padding(horizontal = 2.5.dp, vertical = 4.dp).zIndex(if (down) 1f else 0f)) {
        Box(
            Modifier.fillMaxSize().clip(shape)
                .background(when { gold -> V.Gold; on -> V.Gold.copy(alpha = .28f); special -> V.Surface2; plain -> Color.Transparent; else -> V.Tile })
                .then(if (!plain && !gold) Modifier.border(1.dp, if (down) V.Gold else V.CardEdge, shape) else Modifier)
                .pointerInput(label) {
                    awaitEachGesture {
                        awaitFirstDown(); down = true
                        val up = waitForUpOrCancellation(); down = false
                        if (up != null) onClick()
                    }
                },
            contentAlignment = Alignment.Center,
        ) {
            Text(label, color = if (gold) V.Ink else if (on) V.Gold else V.Cream, fontFamily = V.Sans, fontSize = size.sp, textAlign = TextAlign.Center, maxLines = 1)
        }
        // pop-up preview of the letter above your finger
        if (down && !special && !gold && label.length <= 2) {
            Box(
                Modifier.align(Alignment.TopCenter).offset(y = (-52).dp).size(width = 46.dp, height = 52.dp)
                    .clip(RoundedCornerShape(12.dp)).background(V.Gold),
                contentAlignment = Alignment.Center,
            ) { Text(label, color = V.Ink, fontFamily = V.Sans, fontSize = 26.sp, fontWeight = FontWeight.Medium) }
        }
    }
}

private suspend fun androidx.compose.ui.input.pointer.AwaitPointerEventScope.waitForUpOrCancellation() =
    androidx.compose.foundation.gestures.waitForUpOrCancellation()

/** Backspace: tap to delete; hold to keep deleting, faster the longer you hold. */
@Composable
private fun BackKey(modifier: Modifier, ime: VKeyboard) {
    val scope = rememberCoroutineScope()
    val view = androidx.compose.ui.platform.LocalView.current
    var down by remember { mutableStateOf(false) }
    val shape = RoundedCornerShape(10.dp)
    Box(
        modifier.fillMaxHeight().padding(horizontal = 2.5.dp, vertical = 4.dp).clip(shape).background(V.Surface2)
            .border(1.dp, if (down) V.Gold else V.CardEdge, shape)
            .pointerInput(Unit) {
                awaitEachGesture {
                    awaitFirstDown(); down = true
                    ime.tap(view); ime.backspace()
                    val job = scope.launch { delay(400); var d = 90L; while (true) { ime.backspace(); delay(d); d = (d - 6).coerceAtLeast(30) } }
                    androidx.compose.foundation.gestures.waitForUpOrCancellation(); job.cancel(); down = false
                }
            },
        contentAlignment = Alignment.Center,
    ) { VelthonIcon(VIcon.Back, 22.dp, line = V.Cream, accent = V.Gold) }
}

/** Space: tap for a space; slide left or right along it to move the cursor; long-press to switch keyboards. */
@Composable
private fun SpaceKey(modifier: Modifier, label: String, ime: VKeyboard) {
    val view = androidx.compose.ui.platform.LocalView.current
    val shape = RoundedCornerShape(10.dp)
    var down by remember { mutableStateOf(false) }
    Box(
        modifier.fillMaxHeight().padding(horizontal = 2.5.dp, vertical = 4.dp).clip(shape).background(V.Tile)
            .border(1.dp, if (down) V.Gold else V.CardEdge, shape)
            .pointerInput(Unit) {
                awaitEachGesture {
                    val start = awaitFirstDown(); down = true
                    var moved = 0f; var slid = false
                    val t0 = System.currentTimeMillis()
                    while (true) {
                        val ev = awaitPointerEvent(); val c = ev.changes.first()
                        if (!c.pressed) break
                        moved += c.positionChange().x
                        val steps = (moved / 28f).toInt()
                        if (steps != 0) { slid = true; ime.moveCursor(steps); moved -= steps * 28f; ime.tap(view) }
                        c.consume()
                    }
                    down = false
                    if (!slid) { if (System.currentTimeMillis() - t0 > 600) ime.nextKeyboard() else { ime.tap(view); ime.type(" ") } }
                    start.consume()
                }
            },
        contentAlignment = Alignment.Center,
    ) { Text(label, color = V.Muted, fontFamily = V.Sans, fontSize = 12.sp, letterSpacing = 2.sp) }
}

/** Helpers for setup: is VELTHON's keyboard on and chosen? */
object Keys {
    private fun id(ctx: Context) = "${ctx.packageName}/${VKeyboard::class.java.name}"
    fun enabled(ctx: Context): Boolean = runCatching {
        ctx.getSystemService(InputMethodManager::class.java).enabledInputMethodList.any { it.id == id(ctx) || it.serviceName == VKeyboard::class.java.name }
    }.getOrDefault(false)
    fun chosen(ctx: Context): Boolean = runCatching {
        android.provider.Settings.Secure.getString(ctx.contentResolver, android.provider.Settings.Secure.DEFAULT_INPUT_METHOD)?.contains(VKeyboard::class.java.name) == true
    }.getOrDefault(false)
    fun openEnable(ctx: Context) = tech.velthon.home.Apps.start(ctx, android.content.Intent(android.provider.Settings.ACTION_INPUT_METHOD_SETTINGS))
    fun pick(ctx: Context) = ctx.getSystemService(InputMethodManager::class.java).showInputMethodPicker()
}
