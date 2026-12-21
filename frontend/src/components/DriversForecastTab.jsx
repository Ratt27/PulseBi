import React from 'react';
import FeatureImportanceChart from './FeatureImportanceChart';
import ForecastChart from './ForecastChart';
import WhatIfSimulator from './WhatIfSimulator';

export default function DriversForecastTab({ sessionId, ml, featureRows, factForecast, targetUnit }) {
  return (
    <div className="space-y-4">
      <div className="grid gap-4 lg:grid-cols-12">
        <div className="lg:col-span-6">
          <FeatureImportanceChart ml={ml} featureRows={featureRows} />
        </div>
        <div className="lg:col-span-6">
          <ForecastChart
            forecastSummary={ml.forecast_summary}
            factForecast={factForecast}
            targetCol={ml.target_column}
          />
        </div>
      </div>

      <WhatIfSimulator sessionId={sessionId} ml={ml} targetUnit={targetUnit} />
    </div>
  );
}
