# Apache ECharts for offline reports

`echarts.min.js` is a partial browser build of Apache ECharts 6.1.0. It includes the line and scatter series, Cartesian grid, tooltips, mark lines, and SVG renderer. Keep the license and notice files with the bundle. The report embeds them and hashes the inline script for its Content Security Policy.

To reproduce the build, install `echarts@6.1.0` in a scratch directory and save this entry point beside its `node_modules`.

```js
export { init, use } from 'echarts/core';
import { LineChart, ScatterChart } from 'echarts/charts';
import { GridComponent, TooltipComponent, MarkLineComponent } from 'echarts/components';
import { SVGRenderer } from 'echarts/renderers';
import { use } from 'echarts/core';
use([LineChart, ScatterChart, GridComponent, TooltipComponent, MarkLineComponent, SVGRenderer]);
```

Run esbuild 0.25.12 on this entry point with `--bundle --minify --format=iife --global-name=ReportECharts --legal-comments=none --outfile=echarts.min.js`.
