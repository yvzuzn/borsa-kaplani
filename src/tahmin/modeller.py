"""İstatistiksel tahmin modelleri: ARIMA (statsmodels) ve Prophet.

Hepsi backtest.Model arayüzüne uyar: `fit(egitim)` ve `predict(gecmis) -> Tahmin`
(bir sonraki işlem gününün kapanışı ve %80 güven aralığı).
"""
import logging
import warnings

import numpy as np
import pandas as pd

from src.tahmin.backtest import GUVEN, Tahmin
from src.takvim import sonraki_is_gunu

logging.getLogger("prophet.plot").disabled = True  # "plotly yok" uyarısı gereksiz


def _sessiz_cmdstan():
    # cmdstanpy her eğitimde "Chain [1] start processing" satırları basıyor.
    # Hatalar zaten istisna olarak gelir; günlük satırlarını tamamen kapat.
    logging.getLogger("cmdstanpy").disabled = True


class ArimaModel:
    """Kapanış serisine ARIMA(p,d,q).

    `fit` katsayıları tahmin eder. `predict` katsayıları yeniden tahmin etmeden,
    modele verilen geçmişin son günlerini süzerek (Kalman filtresi) bir gün
    sonrasını tahmin eder; böylece eğitimden sonraki kapanışlar da kullanılır.
    """

    def __init__(self, order=(1, 1, 1)):
        self.order = order

    def fit(self, egitim: pd.DataFrame) -> None:
        from statsmodels.tsa.arima.model import ARIMA

        self.pencere = len(egitim)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")  # yakınsama uyarıları
            self.sonuc = ARIMA(egitim["kapanis"].to_numpy(), order=self.order).fit()

    def predict(self, gecmis: pd.DataFrame) -> Tahmin:
        son_gunler = gecmis["kapanis"].to_numpy()[-self.pencere:]
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            ongoru = self.sonuc.apply(son_gunler).get_forecast(1)
        deger = float(ongoru.predicted_mean[0])
        alt, ust = (float(x) for x in ongoru.conf_int(alpha=1 - GUVEN)[0])
        return Tahmin(deger, alt, ust)

    def ileri(self, gecmis: pd.DataFrame, ufuk: int) -> list[Tahmin]:
        """Sonraki `ufuk` iş günü için tahmin ve %80 aralık (aralık gün geçtikçe genişler)."""
        son_gunler = gecmis["kapanis"].to_numpy()[-self.pencere:]
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            ongoru = self.sonuc.apply(son_gunler).get_forecast(ufuk)
        araliklar = ongoru.conf_int(alpha=1 - GUVEN)
        return [Tahmin(float(d), float(a), float(u))
                for d, (a, u) in zip(ongoru.predicted_mean, araliklar)]


class ProphetModel:
    """Facebook/Meta Prophet: eğilim + haftalık/yıllık mevsimsellik.

    Prophet yeni gözlemle güncellenemez; `predict`, eğitimden sonra gelen
    kapanışları kullanamaz, yalnızca bir sonraki iş gününün tarihini alır.
    """

    def fit(self, egitim: pd.DataFrame) -> None:
        from prophet import Prophet

        _sessiz_cmdstan()
        self.model = Prophet(interval_width=GUVEN, daily_seasonality=False)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")  # Prophet'in kendi pandas uyarıları
            self.model.fit(pd.DataFrame({
                "ds": pd.to_datetime(egitim.index), "y": egitim["kapanis"].to_numpy(),
            }))

    @staticmethod
    def sonraki_gun(gun) -> pd.Timestamp:
        return pd.Timestamp(sonraki_is_gunu(pd.Timestamp(gun).date()))

    def predict(self, gecmis: pd.DataFrame) -> Tahmin:
        gun = self.sonraki_gun(gecmis.index[-1])
        # Aralık örneklemesi tekrarlanabilir olsun ama programın geri kalanının
        # rastgele durumu değişmesin (Prophet yalnız np.random'u kullanır).
        durum = np.random.get_state()
        np.random.seed(0)
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                satir = self.model.predict(pd.DataFrame({"ds": [gun]})).iloc[0]
        finally:
            np.random.set_state(durum)
        return Tahmin(float(satir["yhat"]), float(satir["yhat_lower"]), float(satir["yhat_upper"]))
