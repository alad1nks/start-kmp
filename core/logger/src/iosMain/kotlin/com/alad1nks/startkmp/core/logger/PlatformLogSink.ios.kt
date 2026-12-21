package com.alad1nks.startkmp.core.logger

import platform.Foundation.NSLog

actual fun platformLogSink(): LogSink =
    LogSink { level, message, throwable ->
        NSLog("%@", "[$level] $message")
        if (throwable != null) NSLog("%@", throwable.stackTraceToString())
    }
