package com.alad1nks.startkmp.core.logger

import android.util.Log

private const val TAG = "App"

actual fun platformLogSink(): LogSink =
    LogSink { level, message, throwable ->
        when (level) {
            LogLevel.DEBUG -> Log.d(TAG, message, throwable)
            LogLevel.INFO -> Log.i(TAG, message, throwable)
            LogLevel.WARN -> Log.w(TAG, message, throwable)
            LogLevel.ERROR -> Log.e(TAG, message, throwable)
        }
    }
