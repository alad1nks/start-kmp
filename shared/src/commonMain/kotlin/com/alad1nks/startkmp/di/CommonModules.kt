package com.alad1nks.startkmp.di

import com.alad1nks.startkmp.core.data.di.DataModule
import com.alad1nks.startkmp.core.domain.di.DomainModule
import com.alad1nks.startkmp.core.logger.Logger
import com.alad1nks.startkmp.core.storage.common.di.StorageCommonModule
import com.alad1nks.startkmp.feature.settings.SettingsModule
import org.koin.core.module.Module
import org.koin.dsl.module

private val LoggerModule =
    module {
        single { Logger() }
    }

val CommonModules: List<Module> get() =
    listOf(
        DataModule,
        DomainModule,
        LoggerModule,
        SettingsModule,
        StorageCommonModule,
    )
