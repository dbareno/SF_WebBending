import React from 'react';
import Plot from 'react-plotly.js';

interface ThermalCycleChartProps {
    data: any[];
    title: string;
}

export default function ThermalCycleChart({ data, title }: ThermalCycleChartProps) {
    return (
        <div className="w-full h-[500px] bg-[hsl(var(--color-bg-tertiary))] rounded-lg p-4 border border-[hsl(var(--color-border))]">
            <Plot
                data={data}
                layout={{
                    title: {
                        text: title,
                        font: { color: '#9ca3af' }
                    },
                    autosize: true,
                    paper_bgcolor: 'rgba(0,0,0,0)',
                    plot_bgcolor: 'rgba(0,0,0,0)',
                    font: {
                        color: '#9ca3af'
                    },
                    xaxis: {
                        gridcolor: '#374151',
                        zerolinecolor: '#374151',
                        title: 'Tiempo'
                    },
                    yaxis: {
                        gridcolor: '#374151',
                        zerolinecolor: '#374151',
                        title: 'Temperatura (°C)'
                    },
                    legend: {
                        orientation: 'h',
                        y: -0.2
                    },
                    margin: {
                        l: 50,
                        r: 20,
                        b: 100,
                        t: 50,
                        pad: 4
                    }
                }}
                useResizeHandler={true}
                style={{ width: '100%', height: '100%' }}
                config={{
                    responsive: true,
                    displayModeBar: true,
                    displaylogo: false,
                }}
            />
        </div>
    );
}
