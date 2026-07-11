import { useState } from "react";

const TICKERS = ["COST", "NVDA"] as const;

interface TickerFormProps {
  onSubmit: (ticker: string) => void;
  disabled: boolean;
}

export function TickerForm({ onSubmit, disabled }: TickerFormProps) {
  const [ticker, setTicker] = useState<string>(TICKERS[0]);

  return (
    <form
      className="ticker-form"
      onSubmit={(event) => {
        event.preventDefault();
        onSubmit(ticker);
      }}
    >
      <select
        value={ticker}
        onChange={(event) => setTicker(event.target.value)}
        disabled={disabled}
      >
        {TICKERS.map((value) => (
          <option key={value} value={value}>
            {value}
          </option>
        ))}
      </select>
      <button type="submit" className="btn btn-primary" disabled={disabled}>
        Research
      </button>
    </form>
  );
}
