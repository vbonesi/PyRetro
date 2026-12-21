package com.pyretro.app

import android.content.Context
import androidx.work.*
import java.util.concurrent.TimeUnit

/** Só metadados/diário: nunca baixa ROMs, inicia jogos ou sincroniza saves em segundo plano. */
class LibraryWorker(context:Context,params:WorkerParameters):Worker(context,params) {
    override fun doWork():Result {
        if(!AppSync.enabled)return Result.retry()
        val store=LibraryStore(applicationContext)
        if(!store.prefs.getBoolean("google:connected",false))return Result.success()
        return try { store.cloudLibrary.sync();if(!AppSync.visible)runCatching { store.cloudLibrary.vacuumIfPending() };Result.success() }
        catch(error:Exception) {
            Falhas.registrar(applicationContext,"sincronização","Biblioteca em segundo plano",error)
            store.prefs.edit().putString("library-sync-result","Biblioteca pendente: ${error.message}").putString("library-sync-error",error.message ?: error.javaClass.simpleName).apply()
            if(error is GoogleConsentNeeded || error is JournalFromNewerApp)Result.failure() else Result.retry()
        }
    }
    companion object {
        private fun constraints()=Constraints.Builder().setRequiredNetworkType(NetworkType.CONNECTED).setRequiresBatteryNotLow(true).build()
        fun schedule(context:Context) {
            WorkManager.getInstance(context).enqueueUniquePeriodicWork("pyretro-library-periodic",ExistingPeriodicWorkPolicy.KEEP,
                PeriodicWorkRequest.Builder(LibraryWorker::class.java,15,TimeUnit.MINUTES).setConstraints(constraints()).setInitialDelay(15,TimeUnit.MINUTES).build())
        }
        fun enqueue(context:Context) {
            WorkManager.getInstance(context).enqueueUniqueWork("pyretro-library-now",ExistingWorkPolicy.KEEP,
                OneTimeWorkRequest.Builder(LibraryWorker::class.java).setConstraints(constraints()).setBackoffCriteria(BackoffPolicy.EXPONENTIAL,30,TimeUnit.SECONDS).build())
        }
    }
}
