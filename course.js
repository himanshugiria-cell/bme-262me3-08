const courseRoot = new URL('.', document.currentScript.src);
const courseReady = fetch(new URL('data/course-config.json', courseRoot), {cache:'no-cache'})
  .then(response => {
    if (!response.ok) throw Error('Course settings unavailable');
    return response.json();
  }).then(config => {
    const label = [config.courseCode, config.semester, config.section].join(' · ');
    const name = document.title;
    document.title = [name, config.courseTitle, config.section].filter(Boolean).join(' | ');
    document.querySelectorAll('[data-course]').forEach(el => {
      el.textContent = el.dataset.course === 'label' ? label : config[el.dataset.course];
    });
    return config;
  });
