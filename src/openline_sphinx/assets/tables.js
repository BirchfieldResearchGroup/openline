/* A figure's options, such as its insulator string and its bundle: a select for each that offers a
   choice. A group shows while its option is set to its value, or to every value; a table row
   shows while each option its cells name is set to theirs. One figure belongs to one
   specification or standalone diagram. */
(() => {
  for (const figure of document.querySelectorAll('.openline-figure')) {
    const scope = figure.closest('.openline-spec') || figure;
    const groups = [...figure.querySelectorAll('g[data-ol-option]')];
    const options = new Map();
    for (const { dataset } of groups) {
      if (!options.has(dataset.olOption)) {
        options.set(dataset.olOption, { values: new Map(), every: dataset.olAll });
      }
      options.get(dataset.olOption).values.set(dataset.olValue, dataset.olLabel);
    }
    const selects = new Map();
    for (const [option, { values, every }] of options) {
      if (values.size < 2) continue;
      const select = document.createElement('select');
      select.className = 'ol-control openline-table-filter';
      select.setAttribute('aria-label', option);
      for (const [value, label] of values) select.add(new Option(label, value));
      if (every) select.add(new Option(every, ''));
      selects.set(option, select);
    }
    if (!selects.size) continue;

    const heading = figure.querySelector('.ol-figure-heading');
    const controls = document.createElement('span');
    controls.className = 'ol-figure-controls';
    controls.append(...selects.values());
    const dimensions = heading.querySelector('.ol-dimensions-toggle');
    if (dimensions) controls.append(dimensions);
    heading.append(controls);

    const tables = [...scope.querySelectorAll('table.openline-filterable')];
    const rows = tables.flatMap(table => [...table.tBodies[0].rows]);
    const chosen = element => {
      const select = selects.get(element.dataset.olOption);
      return !select || !select.value || element.dataset.olValue === select.value;
    };
    function apply() {
      for (const group of groups) {
        if (chosen(group)) group.removeAttribute('display');
        else group.setAttribute('display', 'none');
      }
      for (const row of rows) row.hidden = ![...row.querySelectorAll('[data-ol-option]')].every(chosen);
      for (const table of tables) {
        const axis = table.querySelector('tbody [data-ol-option]')?.dataset.olOption;
        table.toggleAttribute('data-ol-filtered', Boolean(selects.get(axis)?.value));
      }
    }
    for (const select of selects.values()) select.addEventListener('change', apply);
    apply();
  }
})();
