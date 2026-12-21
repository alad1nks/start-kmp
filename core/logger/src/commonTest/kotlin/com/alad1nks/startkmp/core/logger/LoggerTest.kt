package com.alad1nks.startkmp.core.logger

import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertSame
import kotlin.test.assertTrue

class LoggerTest {
    private data class Event(val level: LogLevel, val message: String, val throwable: Throwable? = null)

    private val events = mutableListOf<Event>()
    private val recordingSink = LogSink { level, message, throwable -> events.add(Event(level, message, throwable)) }

    @Test
    fun releaseIsSilentByDefault() {
        val logger = Logger(sinks = listOf(recordingSink))
        logger.debug("Starting")
        logger.info("Started")
        logger.warn("Retrying")
        logger.error("Failed", IllegalStateException())

        assertTrue(events.isEmpty())
    }

    @Test
    fun debugForwardsAllLevelsAndOriginalThrowable() {
        val logger = Logger(isDebug = true, sinks = listOf(recordingSink))
        val cause = IllegalStateException("Unavailable")
        logger.debug("Starting")
        logger.info("Started")
        logger.warn("Retrying")
        logger.error("Failed", cause)

        assertEquals(
            listOf(
                Event(LogLevel.DEBUG, "Starting"),
                Event(LogLevel.INFO, "Started"),
                Event(LogLevel.WARN, "Retrying"),
                Event(LogLevel.ERROR, "Failed", cause),
            ),
            events,
        )
        assertSame(cause, events.last().throwable)
    }

    @Test
    fun thresholdsAreIndependentAndInclusive() {
        fun logger(debug: Boolean) =
            Logger(
                isDebug = debug,
                debugMinLevel = LogLevel.INFO,
                releaseMinLevel = LogLevel.WARN,
                sinks = listOf(recordingSink),
            )

        val debug = logger(true)
        debug.debug("Ignored")
        debug.info("Debug build")

        val release = logger(false)
        release.info("Ignored")
        release.warn("Release build")
        release.error("Failed")

        assertEquals(
            listOf(
                Event(LogLevel.INFO, "Debug build"),
                Event(LogLevel.WARN, "Release build"),
                Event(LogLevel.ERROR, "Failed"),
            ),
            events,
        )
    }

    @Test
    fun failingSinkDoesNotPreventDeliveryToNextSink() {
        val failingSink = LogSink { _, _, _ -> error("Sink unavailable") }
        val logger = Logger(isDebug = true, sinks = listOf(failingSink, recordingSink))
        val cause = IllegalArgumentException()

        logger.warn("Retrying", cause)

        assertEquals(listOf(Event(LogLevel.WARN, "Retrying", cause)), events)
    }
}
