"use client";

import React from "react";
import { ForecastView } from "@/components/forecast-view";

export default function RevenueForecastingPage() {
  return (
    <ForecastView
      target="revenue"
      title="Revenue Forecasting"
      description="Automated Python ML pipeline comparing Seasonal Naive, Ridge Regression, Random Forest, XGBoost, and SARIMA with out-of-sample chronological validation."
    />
  );
}
