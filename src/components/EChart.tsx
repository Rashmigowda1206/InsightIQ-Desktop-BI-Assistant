import React, { useEffect, useRef } from "react";
import * as echarts from "echarts";

interface EChartProps {
  option: echarts.EChartsCoreOption;
  height?: number | string;
  className?: string;
  onItemClick?: (params: { name: string; seriesName?: string; value?: unknown }) => void;
}

export const EChart: React.FC<EChartProps> = ({
  option,
  height = 280,
  className = "",
  onItemClick,
}) => {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const chartRef = useRef<echarts.ECharts | null>(null);

  useEffect(() => {
    const el = containerRef.current;
    if (!el) return;

    const instance = echarts.init(el, undefined, { renderer: "canvas" });
    chartRef.current = instance;

    const observer = new ResizeObserver(() => {
      instance.resize();
    });
    observer.observe(el);

    return () => {
      observer.disconnect();
      instance.dispose();
      chartRef.current = null;
    };
  }, []);

  useEffect(() => {
    const instance = chartRef.current;
    if (!instance) return;
    instance.setOption(option, { notMerge: true, lazyUpdate: true });
  }, [option]);

  useEffect(() => {
    const instance = chartRef.current;
    if (!instance || !onItemClick) return;
    const handler = (params: any) => {
      onItemClick({
        name: String(params.name ?? ""),
        seriesName: params.seriesName,
        value: params.value,
      });
    };
    instance.on("click", handler);
    return () => {
      instance.off("click", handler);
    };
  }, [onItemClick]);

  return (
    <div
      ref={containerRef}
      style={{ height: typeof height === "number" ? `${height}px` : height, width: "100%" }}
      className={className}
    />
  );
};
