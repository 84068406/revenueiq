"use client";

import React from "react";
import { ForecastView } from "@/components/forecast-view";

export default function SalesForecastingPage() {
  return (
    <ForecastView
      target="orders"
      title="Sales Volume Forecasting"
      description="Predict upcoming order demand velocity using the exact same chronological ML benchmark pipeline trained on daily order counts."
    />
  );
}
