package com.alad1nks.startkmp.core.logger

actual fun platformLogSink(): LogSink =
    LogSink { level, message, throwable ->
        val text = if (throwable == null) message else "$message\n${throwable.stackTraceToString()}"
        when (level) {
            LogLevel.DEBUG -> console.debug(text)
            LogLevel.INFO -> console.info(text)
            LogLevel.WARN -> console.warn(text)
            LogLevel.ERROR -> console.error(text)
        }
    }
