package com.alad1nks.startkmp.core.logger

enum class LogLevel {
    DEBUG,
    INFO,
    WARN,
    ERROR,
}

/** Called synchronously on the caller's thread. Treat both message and throwable as sensitive. */
fun interface LogSink {
    fun log(level: LogLevel, message: String, throwable: Throwable?)
}

expect fun platformLogSink(): LogSink

/** A null minimum disables logging for that build mode. Release logging is opt-in. */
class Logger(
    isDebug: Boolean = false,
    debugMinLevel: LogLevel? = LogLevel.DEBUG,
    releaseMinLevel: LogLevel? = null,
    sinks: List<LogSink> = listOf(platformLogSink()),
) {
    private val minLevel = if (isDebug) debugMinLevel else releaseMinLevel
    private val sinks = sinks.toList()

    fun debug(message: String, throwable: Throwable? = null) = log(LogLevel.DEBUG, message, throwable)

    fun info(message: String, throwable: Throwable? = null) = log(LogLevel.INFO, message, throwable)

    fun warn(message: String, throwable: Throwable? = null) = log(LogLevel.WARN, message, throwable)

    fun error(message: String, throwable: Throwable? = null) = log(LogLevel.ERROR, message, throwable)

    private fun log(level: LogLevel, message: String, throwable: Throwable?) {
        if (minLevel == null || level < minLevel) return

        for (sink in sinks) {
            try {
                sink.log(level, message, throwable)
            } catch (_: Exception) {
                // A failed sink must not interrupt the caller or prevent delivery to other sinks.
            }
        }
    }
}
