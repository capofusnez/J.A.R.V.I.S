package it.capofusnez.ultron

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent

/** Quando scatta un promemoria mostra la notifica (anche con l'app chiusa). */
class AllarmeReceiver : BroadcastReceiver() {
    override fun onReceive(c: Context, i: Intent) {
        val testo = i.getStringExtra("testo") ?: return
        val id = i.getIntExtra("id", 0)
        val nm = c.getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager
        nm.createNotificationChannel(NotificationChannel("promemoria", "Promemoria", NotificationManager.IMPORTANCE_HIGH))
        val apri = PendingIntent.getActivity(c, 0, Intent(c, MainActivity::class.java), PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT)
        val n = Notification.Builder(c, "promemoria")
            .setSmallIcon(android.R.drawable.ic_popup_reminder)
            .setContentTitle("Ultron")
            .setContentText("Promemoria: $testo")
            .setStyle(Notification.BigTextStyle().bigText("Promemoria: $testo"))
            .setContentIntent(apri)
            .setAutoCancel(true)
            .build()
        nm.notify(id, n)
        c.getSharedPreferences("allarmi", Context.MODE_PRIVATE).edit().remove(id.toString()).apply()
    }
}
