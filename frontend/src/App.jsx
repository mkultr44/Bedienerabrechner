import React, { useState, useEffect } from 'react';

function App() {
  const [screen, setScreen] = useState('START');
  
  const [operatorId, setOperatorId] = useState('');
  const [pin, setPin] = useState('');
  const [balances, setBalances] = useState({
    date: '', time: '',
    cashStart: '', cashEnd: '',
    changeStart: '', changeEnd: ''
  });
  
  const [payouts, setPayouts] = useState([]);
  
  const [currentPayoutAmount, setCurrentPayoutAmount] = useState('');
  const [scannedReceipt, setScannedReceipt] = useState(null); // stores filename from backend
  const [scannedVoucher, setScannedVoucher] = useState(null); // stores filename from backend
  const [isUploading, setIsUploading] = useState(false);

  useEffect(() => {
    if (screen === 'BALANCES') {
      const now = new Date();
      setBalances(prev => ({
        ...prev,
        date: now.toISOString().split('T')[0],
        time: now.toTimeString().split(' ')[0].substring(0, 5)
      }));
    }
  }, [screen]);

  const handleBalancesChange = (e) => {
    setBalances({ ...balances, [e.target.name]: e.target.value });
  };

  const isBalancesComplete = balances.cashStart !== '' && balances.cashEnd !== '' && 
                             balances.changeStart !== '' && balances.changeEnd !== '';

  const handleFileUpload = async (event, type) => {
    const file = event.target.files[0];
    if (!file) return;

    setIsUploading(true);
    try {
      const formData = new FormData();
      formData.append('file', file);

      const res = await fetch('http://localhost:3000/api/upload', {
        method: 'POST',
        body: formData,
      });
      
      if (!res.ok) {
          const errorData = await res.json().catch(() => ({}));
          throw new Error(errorData.message || "Fehler beim Upload. Ist das Backend erreichbar?");
      }
      
      const data = await res.json();
      
      if (type === 'receipt') setScannedReceipt(data.filename);
      if (type === 'voucher') setScannedVoucher(data.filename);
    } catch (error) {
      alert(error.message);
      // Reset input specifically so user can re-select/re-take photo
      event.target.value = null;
    }
    setIsUploading(false);
  };

  const handleNextPayout = (hasMore) => {
    setPayouts([...payouts, { 
      number: payouts.length + 1, 
      amount: currentPayoutAmount,
      receiptFile: scannedReceipt,
      voucherFile: scannedVoucher
    }]);
    
    setCurrentPayoutAmount('');
    setScannedReceipt(null);
    setScannedVoucher(null);

    if (hasMore) {
      setScreen('PAYOUT_ENTRY');
    } else {
      setScreen('SUMMARY');
    }
  };

  const handleSubmit = async () => {
    try {
      const payload = {
        operator_id: operatorId,
        date: balances.date,
        time: balances.time,
        cash_start: parseFloat(balances.cashStart),
        cash_end: parseFloat(balances.cashEnd),
        change_start: parseFloat(balances.changeStart),
        change_end: parseFloat(balances.changeEnd),
        payouts: payouts.map(p => ({
            amount: parseFloat(p.amount),
            receipt_file: p.receiptFile,
            voucher_file: p.voucherFile
        }))
      };

      const res = await fetch('http://localhost:3000/api/settlement', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      });
      
      if (!res.ok) throw new Error("Submission Error");
      setScreen('SUCCESS');
    } catch (error) {
      alert("Speichern fehlgeschlagen! Läuft das Backend?");
    }
  };

  const resetFlow = () => {
    setOperatorId('');
    setPin('');
    setBalances({date: '', time: '', cashStart: '', cashEnd: '', changeStart: '', changeEnd: ''});
    setPayouts([]);
    setCurrentPayoutAmount('');
    setScannedReceipt(null);
    setScannedVoucher(null);
    setScreen('START');
  };

  return (
    <div className="kiosk-container">
      {screen === 'START' && (
        <>
          <h1>Bedienerabrechnung</h1>
          <p className="subtitle">Bitte loggen Sie sich ein</p>
          <div className="input-group" style={{marginTop: '2rem'}}>
            <label>Bedienernummer</label>
            <input 
              type="text" 
              inputMode="numeric"
              pattern="[0-9]*"
              value={operatorId} 
              onChange={e => setOperatorId(e.target.value)} 
              placeholder="z.B. 1001"
            />
          </div>
          <div className="input-group">
            <label>PIN Code</label>
            <input 
              type="password" 
              inputMode="numeric"
              pattern="[0-9]*"
              value={pin} 
              onChange={e => setPin(e.target.value)} 
              placeholder="****"
            />
          </div>
          <div className="button-group">
            <button className="btn-primary" onClick={() => {
              if (pin === '4711') {
                setScreen('BALANCES');
              } else {
                alert('Falscher PIN-Code!');
                setPin('');
              }
            }} disabled={!operatorId || !pin}>
              Weiter →
            </button>
          </div>
        </>
      )}

      {screen === 'BALANCES' && (
        <>
          <h2>Kassenbestand</h2>
          <div className="balances-grid">
            <div className="input-group">
              <label>Datum</label>
              <input type="text" name="date" value={balances.date} readOnly />
            </div>
            <div className="input-group">
              <label>Uhrzeit</label>
              <input type="text" name="time" value={balances.time} readOnly />
            </div>
            
            <div className="input-group">
              <label>Kasse Anfang (€)</label>
              <input type="number" step="0.01" inputMode="decimal" name="cashStart" value={balances.cashStart} onChange={handleBalancesChange} />
            </div>
            <div className="input-group">
              <label>Kasse Ende (€)</label>
              <input type="number" step="0.01" inputMode="decimal" name="cashEnd" value={balances.cashEnd} onChange={handleBalancesChange} />
            </div>
            
            <div className="input-group">
              <label>Wechselgeld Anfang (€)</label>
              <input type="number" step="0.01" inputMode="decimal" name="changeStart" value={balances.changeStart} onChange={handleBalancesChange} />
            </div>
            <div className="input-group">
              <label>Wechselgeld Ende (€)</label>
              <input type="number" step="0.01" inputMode="decimal" name="changeEnd" value={balances.changeEnd} onChange={handleBalancesChange} />
            </div>
          </div>
          
          <div className="button-group row">
            <button className="btn-secondary" onClick={() => setScreen('START')}>← Zurück</button>
            <button className="btn-primary" onClick={() => setScreen('PAYOUT_QUESTION')} disabled={!isBalancesComplete}>
              Weiter →
            </button>
          </div>
        </>
      )}

      {screen === 'PAYOUT_QUESTION' && (
        <>
          <h2>Wurden Auszahlungen getätigt?</h2>
          <p className="subtitle">Bitte wählen Sie, ob Belege abfotografiert werden müssen.</p>
          <div className="button-group row" style={{marginTop: 'auto'}}>
            <button className="btn-secondary" onClick={() => setScreen('SUMMARY')}>Nein</button>
            <button className="btn-primary" onClick={() => setScreen('PAYOUT_ENTRY')}>Ja</button>
          </div>
        </>
      )}

      {screen === 'PAYOUT_ENTRY' && (
        <>
          <h2>Auszahlung #{payouts.length + 1}</h2>
          <div className="input-group" style={{ marginBottom: '2rem' }}>
            <label>Betrag in €</label>
            <input 
              type="number" step="0.01" inputMode="decimal"
              value={currentPayoutAmount} 
              onChange={e => setCurrentPayoutAmount(e.target.value)} 
              placeholder="0.00"
            />
          </div>

          <div style={{ marginBottom: '1rem' }}>
            <label className={`upload-label ${scannedReceipt ? 'scanned' : ''}`}>
              <h3>1. Kassenbeleg Foto</h3>
              {scannedReceipt ? <span style={{color: 'var(--success)'}}>✔ Hochgeladen</span> : <span>{isUploading ? 'Lädt hoch...' : '📷 Tippen für Kamera'}</span>}
              <input type="file" accept="image/*" capture="environment" onChange={(e) => handleFileUpload(e, 'receipt')} disabled={isUploading || scannedReceipt} />
            </label>
            
            <label className={`upload-label ${scannedVoucher ? 'scanned' : ''}`}>
              <h3>2. Quittung Foto</h3>
              {scannedVoucher ? <span style={{color: 'var(--success)'}}>✔ Hochgeladen</span> : <span>{isUploading ? 'Lädt hoch...' : '📷 Tippen für Kamera'}</span>}
              <input type="file" accept="image/*" capture="environment" onChange={(e) => handleFileUpload(e, 'voucher')} disabled={isUploading || scannedVoucher} />
            </label>
          </div>

          <div className="button-group">
            <button className="btn-secondary" onClick={() => handleNextPayout(true)} disabled={!(scannedReceipt && scannedVoucher && currentPayoutAmount)}>
              + Weitere Auszahlung
            </button>
            <button className="btn-primary" onClick={() => handleNextPayout(false)} disabled={!(scannedReceipt && scannedVoucher && currentPayoutAmount)}>
              Weiter zur Übersicht →
            </button>
          </div>
        </>
      )}

      {screen === 'SUMMARY' && (
        <>
          <h2>Übersicht</h2>
          <div className="summary-list">
            <div className="summary-item"><span className="label">Bediener:</span><span className="value">{operatorId}</span></div>
            <div className="summary-item"><span className="label">Kasse Ende:</span><span className="value">{balances.cashEnd} €</span></div>
            <div className="summary-item"><span className="label">W-Geld Ende:</span><span className="value">{balances.changeEnd} €</span></div>
            
            {payouts.length > 0 && <h3 style={{marginTop: '2rem', marginBottom: '1rem'}}>Auszahlungen ({payouts.length})</h3>}
            {payouts.map(p => (
              <div key={p.number} className="summary-item">
                <span className="label">#{p.number} (2 Belege)</span>
                <span className="value">{p.amount} €</span>
              </div>
            ))}
          </div>

          <div className="button-group row">
            <button className="btn-secondary" onClick={() => payouts.length > 0 ? setScreen('PAYOUT_ENTRY') : setScreen('BALANCES')}>← Zurück</button>
            <button className="btn-success" onClick={handleSubmit}>Absenden ✓</button>
          </div>
        </>
      )}

      {screen === 'SUCCESS' && (
        <>
          <div style={{ textAlign: 'center', margin: 'auto' }}>
            <h1 style={{color: 'var(--success)', marginBottom: '1rem'}}>Erfolgreich!</h1>
            <p className="subtitle">Alle Daten & Belege wurden gesichert.</p>
            
            <button className="btn-primary" style={{marginTop: '3rem'}} onClick={resetFlow}>
              Neue Abrechnung starten
            </button>
          </div>
        </>
      )}
    </div>
  );
}

export default App;
