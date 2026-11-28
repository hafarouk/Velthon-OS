package tech.velthon.home

import android.app.Application
import tech.velthon.home.ui.Themes

class VelthonApp : Application() {
    override fun onCreate() {
        super.onCreate()
        Themes.load(this)
    }
}
