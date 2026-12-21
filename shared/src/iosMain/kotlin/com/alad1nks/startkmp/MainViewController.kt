package com.alad1nks.startkmp

import androidx.compose.ui.window.ComposeUIViewController
import com.alad1nks.startkmp.navigation.Navigator
import com.alad1nks.startkmp.ui.App
import platform.Foundation.NSBundle

fun mainViewController(navigator: Navigator) =
    ComposeUIViewController {
        val version = NSBundle.mainBundle.objectForInfoDictionaryKey("CFBundleShortVersionString") as? String
        App(version = version ?: "—", navigator = navigator)
    }
