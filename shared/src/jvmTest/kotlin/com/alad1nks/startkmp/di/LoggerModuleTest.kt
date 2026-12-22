package com.alad1nks.startkmp.di

import com.alad1nks.startkmp.core.logger.Logger
import org.koin.dsl.koinApplication
import kotlin.test.Test
import kotlin.test.assertSame

class LoggerModuleTest {
    @Test
    fun commonModulesProvideOneLoggerPerApplication() {
        val app = koinApplication { modules(CommonModules + PlatformModules) }
        try {
            val logger = app.koin.get<Logger>()
            logger.debug("Application started")
            assertSame(logger, app.koin.get<Logger>())
        } finally {
            app.close()
        }
    }
}
