package com.alad1nks.startkmp

import androidx.compose.ui.window.ComposeUIViewController
import com.alad1nks.startkmp.ui.App
import platform.Foundation.NSBundle

fun mainViewController() =
    ComposeUIViewController {
        val version = NSBundle.mainBundle.objectForInfoDictionaryKey("CFBundleShortVersionString") as? String
        App(version = version ?: "—")
    }
