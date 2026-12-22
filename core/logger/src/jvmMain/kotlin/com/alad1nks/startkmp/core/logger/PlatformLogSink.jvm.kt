package com.alad1nks.startkmp.core.logger

actual fun platformLogSink(): LogSink =
    LogSink { level, message, throwable ->
        val stream = if (level >= LogLevel.WARN) System.err else System.out
        stream.println("[$level] $message")
        throwable?.printStackTrace(stream)
    }
