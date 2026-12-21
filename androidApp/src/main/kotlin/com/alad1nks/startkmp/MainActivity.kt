package com.alad1nks.startkmp

import android.content.Intent
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.runtime.DisposableEffect
import androidx.core.util.Consumer
import com.alad1nks.startkmp.navigation.rememberNavigator
import com.alad1nks.startkmp.ui.App

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        enableEdgeToEdge()
        super.onCreate(savedInstanceState)

        setContent {
            val navigator = rememberNavigator(intent.dataString)
            DisposableEffect(navigator) {
                val listener = Consumer<Intent> { it.dataString?.let(navigator::openLink) }
                addOnNewIntentListener(listener)
                onDispose { removeOnNewIntentListener(listener) }
            }
            App(version = BuildConfig.VERSION_NAME, navigator = navigator)
        }
    }
}
