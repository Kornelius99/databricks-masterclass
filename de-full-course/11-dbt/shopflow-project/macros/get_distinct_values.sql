{% macro get_distinct_values(model, column) %}
    {% set query %}
        select distinct {{ column }} from {{ model }} order by 1
    {% endset %}

    {% if execute %}
        {{ return(run_query(query).columns[0].values() | list) }}
    {% else %}
        {{ return([]) }}
    {% endif %}
{% endmacro %}
