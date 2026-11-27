import { NextResponse } from 'next/server';

export async function GET() {
  return NextResponse.json([
    {
      name: 'AnchoredCenterDetection-v1',
      version: '1.0.0',
      status: 'OPERATIONAL',
      architecture: 'Anchored ResNet18 (4-Channel TIR1/WV/VIS/PMW + Kinematic Prior)',
      task: 'CENTER_DETECTION',
      checkpoint: 'anchored_best_candidate.pt',
      metrics: {
        label: 'Anchored Center Detection — Feasibility Evaluation',
        mean_distance_error_km: 92.80,
        median_distance_error_km: 58.89,
        p25_distance_error_km: 37.73,
        p75_distance_error_km: 94.59,
        max_distance_error_km: 2948.55,
        test_samples: 2168,
        status: 'Evaluated on Unseen Historical Test Split'
      }
    },
    {
      name: 'IntensityEstimation-v1',
      version: '1.0.0',
      status: 'OPERATIONAL',
      architecture: 'PyTorch Multi-Layer Perceptron (Linear 4->64->32->1)',
      task: 'INTENSITY',
      checkpoint: 'models/intensity/best.pt',
      metrics: {
        MAE_kt: 19.02,
        RMSE_kt: 22.88,
        R2: -0.0324,
        sample_count: 1324,
        status: 'Evaluated on Historical IBTrACS Test Partition'
      }
    },
    {
      name: 'TrackForecasting-v1',
      version: '1.0.0',
      status: 'OPERATIONAL',
      architecture: 'PyTorch Recurrent LSTM (2-layer, 128 hidden, 16 forecast points)',
      task: 'TRACK',
      checkpoint: 'models/track_predictor/best.pt',
      metrics: {
        error_3h_km: 42.46,
        error_6h_km: 53.68,
        error_12h_km: 84.71,
        error_24h_km: 168.33,
        error_48h_km: 354.39,
        sample_count: 613,
        status: 'Great-circle Geodesic Evaluation on Test Sequences'
      }
    },
    {
      name: 'RIPrediction-v1',
      version: '1.0.0',
      status: 'OPERATIONAL',
      architecture: 'PyTorch Classifier MLP (Linear 4->64->1, Sigmoid)',
      task: 'RAPID_INTENSIFICATION',
      checkpoint: 'models/rapid_intensification/best.pt',
      metrics: {
        precision: 0.1288,
        recall: 0.8088,
        f1: 0.2222,
        roc_auc: 0.8301,
        sample_count: 1324,
        status: 'Evaluated with Pos-Weight Binary Cross-Entropy on Test Split'
      }
    }
  ]);
}

