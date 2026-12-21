package com.alad1nks.startkmp

import androidx.compose.ui.window.Window
import androidx.compose.ui.window.application
import com.alad1nks.startkmp.navigation.rememberNavigator
import com.alad1nks.startkmp.ui.App

fun main(args: Array<String>) =
    application {
        Window(
            onCloseRequest = ::exitApplication,
            title = "startkmp",
        ) {
            App(navigator = rememberNavigator(args.firstOrNull()))
        }
    }
